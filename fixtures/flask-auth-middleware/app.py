import os

from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/data")
def data():
    return jsonify({"items": [1, 2, 3]})


@app.route("/admin")
def admin():
    return jsonify({"secret": "top secret"})


if __name__ == "__main__":
    app.run()
