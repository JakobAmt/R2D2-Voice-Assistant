import logging
import threading

from flask import Flask, jsonify, render_template, request

from config import WEB_PORT
from skills import system, timer, weather


def start(state, settings, led, press_button):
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

    @app.route("/api/button", methods=["POST"])
    def button():
        press_button()                           # same as the real button
        return jsonify({"success": True})

    @app.route("/api/led")
    def get_led():
        return jsonify(settings.values)

    @app.route("/api/led", methods=["POST"])
    def set_led():
        new = request.get_json()
        settings.update(new)
        led.preview(next((key for key in new if key in settings.values), "standby"))
        return jsonify(settings.values)

    @app.route("/api/led/reset", methods=["POST"])
    def reset_led():
        settings.reset()
        return jsonify(settings.values)

    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=WEB_PORT, threaded=True),
        daemon=True).start()
