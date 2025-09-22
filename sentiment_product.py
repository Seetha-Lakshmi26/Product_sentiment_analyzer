from flask import Flask, jsonify, render_template
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from textblob import TextBlob
import matplotlib.pyplot as plt
import time
import mysql.connector

app = Flask(__name__, template_folder=".")

# ✅ Change this for different product links before each run
PRODUCT_URL = "https://www.flipkart.com/redmi-14c-5g-stargaze-black-128-gb/p/itmd779dc15fba89?pid=MOBH92ADVQY5DX3H&lid=LSTMOBH92ADVQY5DX3HHKOATZ&marketplace=FLIPKART&cmpid=content_mobile_8965229628_gmc"
# ✅ MySQL connection
def get_db_connection(db_name="sentimentdb"):
    return mysql.connector.connect(
        host="localhost",
        user="root",       # change if different
        password="Sl@26062006",       # change if different
        database=db_name
    )

# ✅ Initialize Database + Tables
def init_db():
    # connect without database first
    conn = mysql.connector.connect(
        host="localhost",
        user="root",      # change if different
        password="Sl@26062006"       # change if different
    )
    cursor = conn.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS sentimentdb")
    cursor.close()
    conn.close()

    # connect to sentimentdb and create tables
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_name VARCHAR(255),
            positive_count INT,
            negative_count INT,
            neutral_count INT,
            image_path VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT,
            review_text TEXT,
            sentiment VARCHAR(20),
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    cursor.close()
    conn.close()

# ✅ Scraping reviews
def scrape_reviews():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")

    driver = webdriver.Chrome(options=options)
    driver.get(PRODUCT_URL)
    time.sleep(3)

    try:
        title = driver.find_element(By.CLASS_NAME, "VU-ZEz").text
    except:
        title = "Unknown Product"

    reviews = []
    review_elements = driver.find_elements(By.CLASS_NAME, "ZmyHeo")
    for elem in review_elements[:5]:
        reviews.append(elem.text)

    driver.quit()
    return title, reviews

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/analyze", methods=["GET"])
def analyze_product():
    title, reviews = scrape_reviews()

    sentiments = []
    sentiment_counts = {"Positive": 0, "Negative": 0, "Neutral": 0}

    for review in reviews:
        polarity = TextBlob(review).sentiment.polarity
        if polarity > 0:
            sentiment = "Positive"
        elif polarity < 0:
            sentiment = "Negative"
        else:
            sentiment = "Neutral"

        sentiments.append({"review": review, "sentiment": sentiment})
        sentiment_counts[sentiment] += 1

    # Save chart with unique name
    filename = f"sentiment_chart_{int(time.time())}.png"
    plt.figure(figsize=(5, 4))
    plt.bar(sentiment_counts.keys(), sentiment_counts.values(), color=["green","red","gray"])
    plt.title("Sentiment Distribution")
    plt.xlabel("Sentiment")
    plt.ylabel("Count")
    plt.savefig(filename)
    plt.close()

    # ✅ Save into MySQL
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO products (product_name, positive_count, negative_count, neutral_count, image_path)
        VALUES (%s, %s, %s, %s, %s)
    """, (title, sentiment_counts["Positive"], sentiment_counts["Negative"], sentiment_counts["Neutral"], filename))
    product_id = cursor.lastrowid

    for r in sentiments:
        cursor.execute("""
            INSERT INTO reviews (product_id, review_text, sentiment)
            VALUES (%s, %s, %s)
        """, (product_id, r["review"], r["sentiment"]))

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({
        "product": title,
        "reviews": sentiments,
        "summary": sentiment_counts,
        "image": filename
    })

if __name__ == "__main__":
    init_db()   # ✅ automatically create DB & tables
    app.run(debug=True)
