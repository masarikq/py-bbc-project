"""Небольшой аналитический слой: Pandas агрегирует строки, Plotly строит figure."""
import pandas as pd
import plotly.express as px

def region_summary(rows):
    frame = pd.DataFrame(rows, columns=["region", "price"])
    summary = frame.groupby("region", as_index=False).agg(avg_price=("price", "mean"), tours=("price", "count"))
    return summary

def region_figure(rows):
    return px.bar(region_summary(rows), x="region", y="tours", title="Объекты по регионам")

