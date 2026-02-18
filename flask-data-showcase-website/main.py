'''
Important!
Enter your full name (as it appears on Canvas) and NetID.  
If you are working in a group (maximum of 4 members), include the full names and NetIDs of all your partners.  
If you're working alone, enter `None` for the partner fields.
'''

'''
Project: MP5
Student 1: Srijan Gupta, sgupta285
Student 2: NA, NA
Student 3: NA, NA
Student 4: NA,NA
'''

# Source of data - https://www.kaggle.com/datasets/mohamedasak/imdb-top-250-movies
# Add additional imports if needed

import io
import re
import time
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from flask import Flask, jsonify, make_response, request

app = Flask(__name__)

df = pd.read_csv("main.csv")

home_visits = 0
a_clicks = 0
b_clicks = 0
best_version = None

last_json_request = {}
visitors = set()

def _render_home(version: str) -> str:
    with open("index.html") as f:
        html = f.read()
    if version == "A":
        html = html.replace('donate.html?from=B', 'donate.html?from=A')
        html = html.replace('Welcome B', 'Welcome A')
        html = html.replace('class="variantB"', 'class="variantA"')
        html = html.replace('id="donateLink" href="donate.html?from=B"', 'id="donateLink" href="donate.html?from=A"')
        html = html.replace('id="title" class="variantB"', 'id="title" class="variantA"')
    else:
        html = html.replace('donate.html?from=A', 'donate.html?from=B')
        html = html.replace('Welcome A', 'Welcome B')
        html = html.replace('class="variantA"', 'class="variantB"')
        html = html.replace('id="donateLink" href="donate.html?from=A"', 'id="donateLink" href="donate.html?from=B"')
        html = html.replace('id="title" class="variantA"', 'id="title" class="variantB"')
    return html

@app.route("/")
def home():
    global home_visits, best_version
    if home_visits < 10:
        version = "A" if home_visits % 2 == 0 else "B"
    else:
        if best_version is None:
            version = "A" if a_clicks >= b_clicks else "B"
            best_version = version
        else:
            version = best_version
    home_visits += 1
    return _render_home(version)

@app.route("/donate.html")
def donate():
    global a_clicks, b_clicks
    source = request.args.get("from", "").upper()
    if source == "A":
        a_clicks += 1
    elif source == "B":
        b_clicks += 1
    with open("donate.html") as f:
        return f.read()

@app.route("/browse.html")
def browse_html():
    tbl = df.to_html(index=False)
    return f"<html><body><h1>Browse</h1>{tbl}</body></html>"

@app.route("/browse.json")
def browse_json():
    ip = request.remote_addr or "0.0.0.0"
    now = time.time()
    last = last_json_request.get(ip, 0)
    if now - last < 60:
        resp = make_response(jsonify({"error": "rate limit"}), 429)
        resp.headers["Retry-After"] = "60"
        return resp
    last_json_request[ip] = now
    visitors.add(ip)
    return jsonify(df.to_dict(orient="records"))

@app.route("/visitors.json")
def visitors_json():
    return jsonify(sorted(list(visitors)))

def _svg_response(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    data = buf.getvalue()
    resp = make_response(data)
    resp.headers["Content-Type"] = "image/svg+xml"
    return resp

@app.route("/dashboard1.svg")
def dashboard1():
    bins = request.args.get("bins", default="30")
    try:
        bins = int(bins)
    except:
        bins = 30
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if not numeric_cols:
        counts = df.iloc[:,0].value_counts()
        fig, ax = plt.subplots()
        counts.plot(kind="bar", ax=ax)
        ax.set_xlabel("Category")
        ax.set_ylabel("Count")
        svg_resp = _svg_response(fig)
    else:
        col = numeric_cols[0]
        fig, ax = plt.subplots()
        ax.hist(df[col].dropna(), bins=bins)
        ax.set_xlabel(col)
        ax.set_ylabel("Frequency")
        svg_resp = _svg_response(fig)
    if "bins=" in request.query_string.decode("utf-8"):
        with open("dashboard1-query.svg", "wb") as f:
            f.write(svg_resp.get_data())
    else:
        with open("dashboard1.svg", "wb") as f:
            f.write(svg_resp.get_data())
    return svg_resp

@app.route("/dashboard2.svg")
def dashboard2():
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if len(numeric_cols) >= 2:
        xcol, ycol = numeric_cols[0], numeric_cols[1]
        fig, ax = plt.subplots()
        ax.scatter(df[xcol], df[ycol])
        ax.set_xlabel(xcol)
        ax.set_ylabel(ycol)
    elif len(numeric_cols) == 1:
        xcol = numeric_cols[0]
        fig, ax = plt.subplots()
        ax.plot(df[xcol].reset_index(drop=True))
        ax.set_xlabel("Index")
        ax.set_ylabel(xcol)
    else:
        counts = df.iloc[:,0].value_counts()
        fig, ax = plt.subplots()
        counts.plot(kind="barh", ax=ax)
        ax.set_xlabel("Count")
        ax.set_ylabel("Category")
    svg_resp = _svg_response(fig)
    with open("dashboard2.svg", "wb") as f:
        f.write(svg_resp.get_data())
    return svg_resp

@app.route("/email", methods=["POST"])
def email():
    raw = str(request.data, "utf-8")
    if re.findall(r"^[A-Za-z0-9]+@[A-Za-z0-9]+\.[A-Za-z]{3}$", raw):
        with open("emails.txt", "a") as f:
            f.write(raw + "\n")
        with open("emails.txt") as f:
            num_subscribed = sum(1 for _ in f)
        return jsonify(f"thanks, your subscriber number is {num_subscribed}!")
    return jsonify("Invalid email. Please enter a correct address.")

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True, threaded=False)
