"""Shared Apache Spark session configuration and Windows-safe output helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession


def create_spark_session(
    app_name: str = "MeridianGoods-SparkAnalytics",
    master: str = "local[*]",
    shuffle_partitions: int = 8,
) -> SparkSession:
    """Create a tuned local SparkSession with AQE enabled."""
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")

    spark = (
        SparkSession.builder.master(master)
        .appName(app_name)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.driver.memory", "2g")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.legacy.timeParserPolicy", "LEGACY")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def write_dataframe_csv(df: DataFrame, output_path: str | Path) -> Path:
    """
    Write a Spark DataFrame to a single clean CSV file.

    On Windows without winutils.exe/HADOOP_HOME, Spark's native FileOutputCommitter
    can raise UnsatisfiedLinkError. Converting curated outputs via toPandas() when
    HADOOP_HOME is absent keeps the Spark computation 100% distributed while writing
    clean, portable CSV artifacts.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt" and not os.environ.get("HADOOP_HOME"):
        df.toPandas().to_csv(out, index=False, encoding="utf-8")
    else:
        tmp_dir = out.parent / f".tmp_{out.stem}"
        df.coalesce(1).write.mode("overwrite").option("header", "true").csv(str(tmp_dir))
        part_files = list(tmp_dir.glob("part-*.csv"))
        if part_files:
            part_files[0].replace(out)
        for leftover in tmp_dir.glob("*"):
            leftover.unlink(missing_ok=True)
        tmp_dir.rmdir()
    return out
