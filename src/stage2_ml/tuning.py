"""
Phase 5c: hyperparameter tuning with CrossValidator and ParamGridBuilder.

stage2_ml/classification.py compares algorithms at fixed, hand-chosen settings. This
phase tunes the winner (Random Forest on the full feature set) properly, so the
reported score is not an artefact of one lucky configuration.

Cost control: a k-fold cross-validation over a g-point grid is k*g full fits.
A 4-point grid at 3 folds is 12 fits, which is unaffordable on 8.6 M training
rows. We tune on a sample of the TRAINING fold only, then refit the winning
configuration on the full training fold and score the untouched test fold. The
test set is never sampled and never seen during tuning, so the final number
stays comparable with p05_classification.

  source env.sh && python src/stage2_ml/tuning.py
"""
import time

from pyspark.ml import Pipeline
from pyspark.ml.classification import RandomForestClassifier
from pyspark.ml.evaluation import (BinaryClassificationEvaluator,
                                   MulticlassClassificationEvaluator)
from pyspark.ml.feature import (OneHotEncoder, StandardScaler, StringIndexer,
                                VectorAssembler, VectorSizeHint)
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from pyspark.sql import functions as F

from common import config
from stage2_ml.features import CATEGORICAL_EDIT_FEATURES, NUMERIC_EDIT_FEATURES
from stage2_ml.classification import actor_split, evaluate
from common.spark_utils import banner, get_spark, save_metrics, timed

TUNE_SAMPLE = 0.10     # fraction of the TRAIN fold used for the grid search
FOLDS = 3


def build_pipeline(model):
    idx = StringIndexer(inputCols=CATEGORICAL_EDIT_FEATURES,
                        outputCols=[f"{c}_idx" for c in CATEGORICAL_EDIT_FEATURES],
                        handleInvalid="keep")
    ohe = OneHotEncoder(inputCols=[f"{c}_idx" for c in CATEGORICAL_EDIT_FEATURES],
                        outputCols=[f"{c}_ohe" for c in CATEGORICAL_EDIT_FEATURES],
                        handleInvalid="keep")
    num = VectorAssembler(inputCols=NUMERIC_EDIT_FEATURES, outputCol="num_raw",
                          handleInvalid="keep")
    sca = StandardScaler(inputCol="num_raw", outputCol="num_scaled",
                         withMean=True, withStd=True)
    hint = VectorSizeHint(inputCol="cmt_svd", size=config.SVD_K,
                          handleInvalid="skip")
    asm = VectorAssembler(
        inputCols=["num_scaled"] + [f"{c}_ohe" for c in CATEGORICAL_EDIT_FEATURES]
                  + ["cmt_svd"],
        outputCol="features", handleInvalid="keep")
    return Pipeline(stages=[idx, ohe, num, sca, hint, asm, model])


def main():
    spark = get_spark("p05_tuning")
    banner("PHASE 5c: HYPERPARAMETER TUNING (CrossValidator)")

    df = spark.read.parquet(str(config.EDIT_FEATURES))
    train, test = actor_split(df, config.TRAIN_FRACTION, config.SEED)
    tune = train.sample(False, TUNE_SAMPLE, seed=config.SEED).cache()
    n_tune, n_test = tune.count(), test.count()
    print(f"  grid search on {n_tune:,} rows ({TUNE_SAMPLE:.0%} of train)")
    print(f"  final evaluation on {n_test:,} untouched test rows")

    rf = RandomForestClassifier(labelCol="label_bot", featuresCol="features",
                                maxBins=48, seed=config.SEED)
    pipe = build_pipeline(rf)

    grid = (ParamGridBuilder()
            .addGrid(rf.numTrees, [20, 40])
            .addGrid(rf.maxDepth, [5, 10])
            .build())
    print(f"  grid: {len(grid)} configurations x {FOLDS} folds "
          f"= {len(grid) * FOLDS} fits")

    auc = BinaryClassificationEvaluator(labelCol="label_bot",
                                        rawPredictionCol="rawPrediction",
                                        metricName="areaUnderROC")
    cv = CrossValidator(estimator=pipe, estimatorParamMaps=grid,
                        evaluator=auc, numFolds=FOLDS,
                        parallelism=2, seed=config.SEED)

    t0 = time.time()
    with timed("cross-validated grid search"):
        cv_model = cv.fit(tune)
    tune_secs = time.time() - t0

    # pair each grid point with its mean cross-validated metric
    results = []
    for params, metric in zip(grid, cv_model.avgMetrics):
        cfg = {p.name: v for p, v in params.items()}
        results.append({**cfg, "cv_roc_auc": float(metric)})
    results.sort(key=lambda r: -r["cv_roc_auc"])
    print("\n  grid results (mean ROC-AUC across folds):")
    for r in results:
        print(f"    numTrees={r['numTrees']:>3} maxDepth={r['maxDepth']:>3}"
              f"  ->  {r['cv_roc_auc']:.4f}")
    best_cfg = {k: v for k, v in results[0].items() if k != "cv_roc_auc"}
    print(f"\n  best configuration: {best_cfg}")

    # refit the winner on the FULL training fold, score the untouched test fold
    with timed("refit best config on full train"):
        final = build_pipeline(RandomForestClassifier(
            labelCol="label_bot", featuresCol="features", maxBins=48,
            seed=config.SEED, **best_cfg)).fit(train)
    pred = final.transform(test)
    tuned = evaluate(pred)
    print(f"  tuned  ROC-AUC {tuned['roc_auc']:.4f} | PR-AUC {tuned['pr_auc']:.4f}"
          f" | bot-F1 {tuned['bot_f1']:.4f}")

    baseline = None
    try:
        import json
        prev = json.loads((config.METRICS / "p05_classification.json").read_text())
        baseline = prev["results"]["random_forest__full"]
        print(f"  baseline (numTrees=40, maxDepth=10, untuned) "
              f"ROC-AUC {baseline['roc_auc']:.4f}")
        print(f"  delta from tuning: {tuned['roc_auc'] - baseline['roc_auc']:+.4f}")
    except Exception as e:
        print(f"  (baseline comparison unavailable: {e})")

    save_metrics("p05_tuning", {
        "method": f"CrossValidator, {FOLDS}-fold, "
                  f"{len(grid)}-point ParamGrid = {len(grid)*FOLDS} fits",
        "tuned_on": f"{TUNE_SAMPLE:.0%} sample of the train fold ({n_tune} rows)",
        "evaluated_on": f"full untouched test fold ({n_test} rows)",
        "grid_seconds": tune_secs,
        "grid_results": results,
        "best_config": best_cfg,
        "tuned": tuned,
        "baseline": baseline,
        "delta_roc_auc": (tuned["roc_auc"] - baseline["roc_auc"]) if baseline else None,
    })
    spark.stop()


if __name__ == "__main__":
    main()
