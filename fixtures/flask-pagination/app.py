from flask import Flask, jsonify, request

app = Flask(__name__)

ITEMS = [{"id": i, "name": f"item-{i}"} for i in range(1, 11)]


@app.route("/items")
def list_items():
    return jsonify({"items": ITEMS})


if __name__ == "__main__":
    app.run()
