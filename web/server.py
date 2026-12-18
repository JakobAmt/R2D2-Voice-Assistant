import logging
import threading

from flask import Flask, jsonify, render_template

from config import WEB_PORT
from skills import system, timer, weather


def start(state):
    """Runs the dashboard in the background."""
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app = Flask(__name__)

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/status")
    def status():
        return jsonify({**state.for_dashboard(), **system.stats()})

    @app.route("/api/clock")
    def clock():
        return jsonify({"time": timer.get_time_raw(), "date": timer.get_date_raw()})

    @app.route("/api/weather")
    def get_weather():
        return jsonify({"weather": weather.get_weather()})

    @app.route("/api/reset_memory", methods=["POST"])
    def reset_memory():
        state.clear_chat()
        return jsonify({"success": True})

    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=WEB_PORT, threaded=True),
        daemon=True).start()
