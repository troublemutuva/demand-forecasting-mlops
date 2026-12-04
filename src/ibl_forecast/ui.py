"""Gradio web form for demand predictions (mounted on the FastAPI app at /ui)."""
import gradio as gr

from .config import CATEGORIES, REGIONS


def make_handler(predict_fn):
    """Wrap predict_fn(payload) -> (units, version) into a Gradio-friendly function."""

    def handler(category, region, week, tourism, price, promo, lag_1, lag_4):
        payload = {
            "category": category,
            "region": region,
            "week_of_year": int(week),
            "tourism_index": float(tourism),
            "price_mur": float(price),
            "promo": int(bool(promo)),
            "lag_1": float(lag_1),
            "lag_4": float(lag_4),
        }
        try:
            units, version = predict_fn(payload)
        except Exception as exc:  # shown to the user instead of a stack trace
            raise gr.Error(str(exc)) from exc
        change = (units - payload["lag_1"]) / payload["lag_1"] * 100 if payload["lag_1"] else 0.0
        return f"{units:,.0f} units", f"{change:+.1f}% vs last week", f"Model version: {version}"

    return handler


def build_ui(predict_fn) -> gr.Blocks:
    with gr.Blocks(title="Demand Forecasting using MLOps") as demo:
        gr.Markdown(
            "# Demand Forecasting using MLOps\n"
            "Predict next-week demand for Mauritian business clusters. "
            "Every prediction is tracked in Prometheus/Grafana, including data-drift checks."
        )
        with gr.Row():
            with gr.Column():
                category = gr.Dropdown(list(CATEGORIES), value=CATEGORIES[0], label="Category")
                region = gr.Dropdown(list(REGIONS), value=REGIONS[0], label="Region")
                week = gr.Slider(1, 53, value=51, step=1, label="Week of year")
                tourism = gr.Slider(0, 150, value=90, step=1, label="Tourism index")
                price = gr.Number(value=85, label="Price (MUR)", minimum=1)
                promo = gr.Checkbox(value=False, label="Promotion running")
                lag_1 = gr.Number(value=1500, label="Units sold last week", minimum=0)
                lag_4 = gr.Number(value=1400, label="Units sold 4 weeks ago", minimum=0)
                button = gr.Button("Predict", variant="primary")
            with gr.Column():
                units = gr.Textbox(label="Predicted weekly demand", interactive=False)
                change = gr.Textbox(label="Change", interactive=False)
                version = gr.Textbox(label="Model", interactive=False)
        button.click(
            make_handler(predict_fn),
            inputs=[category, region, week, tourism, price, promo, lag_1, lag_4],
            outputs=[units, change, version],
            api_name=False,
        )
    return demo
