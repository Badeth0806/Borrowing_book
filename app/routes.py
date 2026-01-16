from flask import Blueprint, render_template, session, request, redirect, url_for, flash
from .decorators import login_required, role_required
from .models import UserActivity, User, Book, BorrowedBook
from . import db
from datetime import datetime

bp = Blueprint("main", __name__)

# --------------------
# Public routes
# --------------------
@bp.route("/")
def index():
    return render_template("home.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@bp.route("/profile")
@login_required
def profile():
    user_id = session["user_id"]
    user = User.query.get(user_id)
    return render_template("profile.html", user=user)


# --------------------
# Book management (user)
# --------------------
@bp.route("/books", methods=["GET", "POST"])
@login_required
def books():
    user_id = session["user_id"]

    if request.method == "POST":
        title = request.form["title"].strip()
        author = request.form["author"].strip()
        genre = request.form["genre"].strip()

        # Validation
        if not title:
            flash("Title cannot be empty.", "warning")
            return redirect(url_for("main.books"))
        if not author or any(char.isdigit() for char in author):
            flash("Author cannot be empty or contain numbers.", "warning")
            return redirect(url_for("main.books"))
        if not genre or any(char.isdigit() for char in genre):
            flash("Genre cannot be empty or contain numbers.", "warning")
            return redirect(url_for("main.books"))

        book = Book(title=title, author=author, genre=genre, user_id=user_id)
        db.session.add(book)
        db.session.commit()
        flash("Book added successfully!", "success")
        return redirect(url_for("main.books"))

    books = Book.query.filter_by(user_id=user_id).order_by(Book.title).all()
    return render_template("books.html", books=books)


@bp.route("/books/edit/<int:book_id>", methods=["GET", "POST"])
@login_required
def edit_book(book_id):
    book = Book.query.get_or_404(book_id)

    if request.method == "POST":
        title = request.form["title"].strip()
        author = request.form["author"].strip()
        genre = request.form["genre"].strip()

        if any(char.isdigit() for char in author):
            flash("Author name cannot contain numbers.", "warning")
            return redirect(url_for("main.edit_book", book_id=book_id))
        if any(char.isdigit() for char in genre):
            flash("Genre cannot contain numbers.", "warning")
            return redirect(url_for("main.edit_book", book_id=book_id))

        book.title = title
        book.author = author
        book.genre = genre
        db.session.commit()
        flash("Book updated successfully!", "success")
        return redirect(url_for("main.books"))

    return render_template("edit_book.html", book=book)


@bp.route("/books/delete/<int:book_id>")
@login_required
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    flash("Book deleted successfully!", "success")
    return redirect(url_for("main.books"))


# --------------------
# Admin area
# --------------------
@bp.route("/admin", methods=["GET", "POST"])
@login_required
@role_required("admin")
def admin_area():
    if request.method == "POST":
        email = request.form["email"].lower()
        password = request.form["password"]
        role = request.form["role"]

        if User.query.filter_by(email=email).first():
            flash("Email already exists.", "warning")
        else:
            user = User(email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("User created successfully!", "success")

        return redirect(url_for("main.admin_area"))

    users = User.query.all()
    return render_template("admin/admin.html", users=users)


# --------------------
# Borrow books (user)
# --------------------
@bp.route("/borrow", methods=["GET", "POST"])
@login_required
def borrow_book():
    user_id = session["user_id"]
    books = Book.query.all()

    if request.method == "POST":
        book_id = request.form["book_id"]
        book = Book.query.get(book_id)

        if not book:
            flash("Book not found.", "danger")
        else:
            # Check if already borrowed
            existing = BorrowedBook.query.filter_by(user_id=user_id, book_id=book_id).first()
            if existing:
                flash("You already requested/borrowed this book.", "warning")
            else:
                borrowed = BorrowedBook(user_id=user_id, book_id=book_id, status="pending")
                db.session.add(borrowed)
                db.session.commit()
                flash(f"Borrow request for '{book.title}' submitted!", "success")
                return redirect(url_for("main.borrow_book"))

    borrowed_books = BorrowedBook.query.filter_by(user_id=user_id).all()
    return render_template("borrow_book.html", books=books, borrowed_books=borrowed_books)


# --------------------
# Admin borrow logs & approvals
# --------------------
@bp.route("/logs")
@login_required
@role_required("admin")
def borrow_logs():
    borrow_requests = BorrowedBook.query.order_by(BorrowedBook.borrowed_on.desc()).all()
    return render_template("logs.html", borrow_requests=borrow_requests)


@bp.route("/approve_borrow/<int:borrow_id>")
@login_required
@role_required("admin")
def approve_borrow(borrow_id):
    borrow = BorrowedBook.query.get_or_404(borrow_id)
    borrow.status = "borrowed"
    db.session.commit()
    flash(f"Borrow request approved for {borrow.user.email}", "success")
    return redirect(url_for("main.borrow_logs"))


@bp.route("/reject_borrow/<int:borrow_id>")
@login_required
@role_required("admin")
def reject_borrow(borrow_id):
    borrow = BorrowedBook.query.get_or_404(borrow_id)
    borrow.status = "rejected"
    db.session.commit()
    flash(f"Borrow request rejected for {borrow.user.email}", "danger")
    return redirect(url_for("main.borrow_logs"))


# --------------------
# Admin borrow history
# --------------------
@bp.route("/borrow_history")
@login_required
@role_required("admin")
def borrow_history():
    borrowed_books = BorrowedBook.query.filter(BorrowedBook.status.in_(["borrowed", "returned"])).all()
    return render_template("borrow_history.html", borrowed_books=borrowed_books)


@bp.route("/mark_returned/<int:borrow_id>")
@login_required
@role_required("admin")
def mark_returned(borrow_id):
    borrow = BorrowedBook.query.get_or_404(borrow_id)
    borrow.status = "returned"
    borrow.returned_on = datetime.utcnow()
    db.session.commit()
    flash(f"{borrow.book.title} marked as returned by {borrow.user.email}", "success")
    return redirect(url_for("main.borrow_history"))
