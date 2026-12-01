import html
import logging

from chalice import Chalice, NotFoundError, Response

from chalicelib.analyze import COLLECTION, DATABASE, analyze_book, connect

# Your public bucket from Lab 06
BUCKET = "public-myp4vd"

app = Chalice(app_name="book-analyzer")
# Show the logger.info lines of analyze.py in CloudWatch
logging.getLogger().setLevel(logging.INFO)


@app.on_s3_event(bucket=BUCKET, events=["s3:ObjectCreated:*"], suffix=".txt")
def analyze_new_book(event):
    """Analyze a book when it is uploaded to BUCKET."""
    analyze_book(event.bucket, event.key)


# Lab 10: the API routes. They only read from MongoDB; none of them changes data.

# Projection for get_book(): all fields except runs and llm_analysis.at.
# Those fields hold dates, which Chalice cannot serialize as JSON.
BOOK_FIELDS = {"runs": 0, "llm_analysis.at": 0}


@app.route("/")
def index():
    """Return the number of books in the collection."""
    client = connect()
    try:
        count = client[DATABASE][COLLECTION].count_documents({})
    finally:
        client.close()
    return {"books": count}


@app.route("/books")
def list_books():
    """Return the books sorted by title, optionally filtered by author."""
    query_params = app.current_request.query_params or {}
    query = {}
    if "author" in query_params:
        query["author"] = query_params["author"]

    client = connect()
    try:
        books = client[DATABASE][COLLECTION]
        return list(
            books.find(query, {"title": 1, "author": 1}).sort("title", 1)
        )
    finally:
        client.close()


@app.route("/books/{key}")
def get_book(key):
    """Return one book without date fields, or a 404 if it does not exist."""
    client = connect()
    try:
        book = client[DATABASE][COLLECTION].find_one({"_id": key}, BOOK_FIELDS)
    finally:
        client.close()

    if book is None:
        raise NotFoundError(f"No book with key {key}")
    return book


@app.route("/page")
def page():
    """Return the book list as an HTML page for a browser."""
    rows = []
    for book in list_books():
        key = html.escape(book["_id"])
        title = html.escape(book.get("title", "(no title)"))
        author = html.escape(book.get("author", "(unknown author)"))
        rows.append(f'<li><a href="books/{key}">{title}</a> by {author}</li>')
    body = (
        "<!doctype html><title>My books</title><h1>My books</h1><ul>"
        + "".join(rows)
        + "</ul>"
    )
    return Response(
        body=body,
        status_code=200,
        headers={"Content-Type": "text/html"},
    )


@app.route("/authors")
def list_authors():
    """Return each author name once, sorted alphabetically."""
    client = connect()
    try:
        authors = client[DATABASE][COLLECTION].distinct("author")
        return sorted(authors)
    finally:
        client.close()
