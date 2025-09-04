# Databricks notebook source
# MAGIC %pip install streamlit
# MAGIC
# MAGIC import streamlit as st
# MAGIC from pyspark.sql import functions as F
# MAGIC
# MAGIC st.set_page_config(page_title="Vaccine Gap Finder", layout="wide")
# MAGIC st.title("Vaccine Gap Finder (HEDIS-lite)")
# MAGIC
# MAGIC gaps = spark.table("vaccine_gap_finder.hls_demo.v_vax_care_gaps")  # adjust schema if needed
# MAGIC
# MAGIC # Controls
# MAGIC min_age = st.slider("Minimum age", 0, 90, 0)
# MAGIC only_with_gap = st.checkbox("Show only patients with ≥1 gap", True)
# MAGIC which_gaps = st.multiselect("Gap types", ["flu","tdap","zoster"], default=["flu","tdap","zoster"])
# MAGIC
# MAGIC df = gaps.filter(F.col("age") >= min_age)
# MAGIC if only_with_gap:
# MAGIC     df = df.filter(
# MAGIC         ((F.col("gap_flu")==1)    if "flu" in which_gaps else F.lit(False)) |
# MAGIC         ((F.col("gap_tdap")==1)   if "tdap" in which_gaps else F.lit(False)) |
# MAGIC         ((F.col("gap_zoster")==1) if "zoster" in which_gaps else F.lit(False))
# MAGIC     )
# MAGIC
# MAGIC # Summary
# MAGIC st.subheader("Summary")
# MAGIC summary = df.agg(
# MAGIC     F.sum("gap_flu").alias("due_flu"),
# MAGIC     F.sum("gap_tdap").alias("due_tdap"),
# MAGIC     F.sum("gap_zoster").alias("due_zoster"),
# MAGIC     F.count("*").alias("members_shown")
# MAGIC ).toPandas()
# MAGIC st.dataframe(summary, use_container_width=True)
# MAGIC
# MAGIC # Table
# MAGIC st.subheader("Members")
# MAGIC cols = ["patient_id","age","gender","gap_flu","gap_tdap","gap_zoster","last_flu","last_tdap","last_zoster"]
# MAGIC pdf = df.select(*cols).toPandas()
# MAGIC st.dataframe(pdf, use_container_width=True)
# MAGIC
# MAGIC # Download
# MAGIC st.download_button(
# MAGIC     "Download CSV",
# MAGIC     data=pdf.to_csv(index=False),
# MAGIC     file_name="vaccine_gaps.csv",
# MAGIC     mime="text/csv"
# MAGIC )