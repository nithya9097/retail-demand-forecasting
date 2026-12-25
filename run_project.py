"""Run the full project in order."""
from generate_data import generate, RAW
from etl import run_etl
from forecast import run_forecast
from dashboard import build_dashboard

if __name__ == "__main__":
    if not RAW.exists():
        generate()
    run_etl()
    run_forecast()
    build_dashboard()
    print("Done. Open outputs/dashboard.html in your browser.")
