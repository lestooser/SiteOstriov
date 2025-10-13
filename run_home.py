from flask import Flask, render_template
import json, os

BASE = os.path.dirname(__file__)
app = Flask(
    __name__,
    static_folder=os.path.join("hunt_app", "static"),
    template_folder=os.path.join("hunt_app", "templates"),
)

@app.route("/")
def home():
    path = os.path.join(BASE, "hunt_app", "content.json")
    content = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = json.load(f)
    # ВАЖНО: путь без "public/". Он относителен к template_folder
    return render_template("home/main.html", content=content)

if __name__ == "__main__":
    app.run(debug=True, port=5050)
