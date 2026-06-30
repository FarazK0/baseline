from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/data")
def data():
    return jsonify({"result": "ok"})


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/items")
def items():
    return jsonify({"items": [1, 2, 3]})


if __name__ == "__main__":
    app.run()
