import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func
from config import Config
from extensions import db, login_manager, csrf
from models import Garage, User, Customer, Vehicle, RepairJob, Appointment, Payment


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    @app.context_processor
    def inject_globals():
        return {"now": datetime.utcnow}

    def garage_query(model):
        return model.query.filter_by(garage_id=current_user.garage_id)

    def get_garage_record(model, record_id):
        record = garage_query(model).filter_by(id=record_id).first()
        if record is None:
            abort(404)
        return record

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            garage_name = request.form.get("garage_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not all([name, garage_name, email, password]):
                flash("Please complete every required field.", "error")
            elif len(password) < 8:
                flash("Password must contain at least 8 characters.", "error")
            elif User.query.filter_by(email=email).first():
                flash("An account with that email already exists.", "error")
            else:
                garage = Garage(name=garage_name)
                db.session.add(garage)
                db.session.flush()
                user = User(garage_id=garage.id, name=name, email=email)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Your FIXTRACK workspace is ready.", "success")
                return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for("dashboard"))
            flash("Email or password is incorrect.", "error")
        return render_template("login.html")

    @app.post("/logout")
    @login_required
    def logout():
        logout_user()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        jobs = garage_query(RepairJob)
        return render_template(
            "dashboard.html",
            customer_count=garage_query(Customer).count(),
            vehicle_count=garage_query(Vehicle).count(),
            open_jobs=jobs.filter(RepairJob.status.notin_(["Completed", "Collected"])).count(),
            revenue=db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter_by(garage_id=current_user.garage_id).scalar(),
            recent_jobs=jobs.order_by(RepairJob.created_at.desc()).limit(6).all(),
        )

    @app.route("/customers", methods=["GET", "POST"])
    @login_required
    def customers():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            email = request.form.get("email", "").strip()
            if not name or not phone:
                flash("Customer name and phone are required.", "error")
            else:
                db.session.add(Customer(garage_id=current_user.garage_id, name=name, phone=phone, email=email or None))
                db.session.commit()
                flash("Customer added.", "success")
                return redirect(url_for("customers"))
        return render_template("customers.html", customers=garage_query(Customer).order_by(Customer.name).all())

    @app.route("/vehicles", methods=["GET", "POST"])
    @login_required
    def vehicles():
        customers_list = garage_query(Customer).order_by(Customer.name).all()
        if request.method == "POST":
            customer_id = request.form.get("customer_id", type=int)
            customer = garage_query(Customer).filter_by(id=customer_id).first()
            registration = request.form.get("registration", "").strip().upper()
            make = request.form.get("make", "").strip()
            model = request.form.get("model", "").strip()
            year = request.form.get("year", type=int)
            if not customer or not registration or not make or not model:
                flash("Select a valid customer and complete the vehicle details.", "error")
            elif garage_query(Vehicle).filter(func.lower(Vehicle.registration) == registration.lower()).first():
                flash("That registration is already recorded in this garage.", "error")
            else:
                db.session.add(Vehicle(garage_id=current_user.garage_id, customer_id=customer.id, registration=registration, make=make, model=model, year=year))
                db.session.commit()
                flash("Vehicle added.", "success")
                return redirect(url_for("vehicles"))
        return render_template("vehicles.html", vehicles=garage_query(Vehicle).order_by(Vehicle.registration).all(), customers=customers_list)

    @app.route("/jobs", methods=["GET", "POST"])
    @login_required
    def jobs():
        customers_list = garage_query(Customer).order_by(Customer.name).all()
        vehicles_list = garage_query(Vehicle).order_by(Vehicle.registration).all()
        if request.method == "POST":
            customer = garage_query(Customer).filter_by(id=request.form.get("customer_id", type=int)).first()
            vehicle = garage_query(Vehicle).filter_by(id=request.form.get("vehicle_id", type=int)).first()
            description = request.form.get("description", "").strip()
            cost = request.form.get("estimated_cost", type=float)
            if not customer or not vehicle or vehicle.customer_id != customer.id or not description or cost is None or cost < 0:
                flash("Check the customer, vehicle, description and estimated cost.", "error")
            else:
                db.session.add(RepairJob(garage_id=current_user.garage_id, customer_id=customer.id, vehicle_id=vehicle.id, description=description, estimated_cost=cost))
                db.session.commit()
                flash("Repair job created.", "success")
                return redirect(url_for("jobs"))
        return render_template("jobs.html", jobs=garage_query(RepairJob).order_by(RepairJob.created_at.desc()).all(), customers=customers_list, vehicles=vehicles_list, statuses=RepairJob.STATUSES)

    @app.post("/jobs/<int:job_id>/status")
    @login_required
    def update_job_status(job_id):
        job = get_garage_record(RepairJob, job_id)
        status = request.form.get("status")
        if status not in RepairJob.STATUSES:
            abort(400)
        job.status = status
        db.session.commit()
        flash("Job status updated.", "success")
        return redirect(url_for("jobs"))

    @app.route("/appointments", methods=["GET", "POST"])
    @login_required
    def appointments():
        customers_list = garage_query(Customer).order_by(Customer.name).all()
        if request.method == "POST":
            customer = garage_query(Customer).filter_by(id=request.form.get("customer_id", type=int)).first()
            raw_date = request.form.get("scheduled_at", "")
            reason = request.form.get("reason", "").strip()
            try:
                scheduled_at = datetime.fromisoformat(raw_date)
            except ValueError:
                scheduled_at = None
            if not customer or not scheduled_at or not reason:
                flash("Complete the appointment details.", "error")
            else:
                db.session.add(Appointment(garage_id=current_user.garage_id, customer_id=customer.id, scheduled_at=scheduled_at, reason=reason))
                db.session.commit()
                flash("Appointment booked.", "success")
                return redirect(url_for("appointments"))
        return render_template("appointments.html", appointments=garage_query(Appointment).order_by(Appointment.scheduled_at).all(), customers=customers_list)

    @app.route("/payments", methods=["GET", "POST"])
    @login_required
    def payments():
        customers_list = garage_query(Customer).order_by(Customer.name).all()
        jobs_list = garage_query(RepairJob).order_by(RepairJob.created_at.desc()).all()
        if request.method == "POST":
            customer = garage_query(Customer).filter_by(id=request.form.get("customer_id", type=int)).first()
            job_id = request.form.get("job_id", type=int)
            job = garage_query(RepairJob).filter_by(id=job_id).first() if job_id else None
            amount = request.form.get("amount", type=float)
            method = request.form.get("method", "").strip()
            if not customer or (job_id and (not job or job.customer_id != customer.id)) or amount is None or amount <= 0 or method not in ["Cash", "Mobile money", "Bank transfer", "Card", "Other"]:
                flash("Check the payment details. Amount must be greater than zero.", "error")
            else:
                db.session.add(Payment(garage_id=current_user.garage_id, customer_id=customer.id, job_id=job.id if job else None, amount=amount, method=method, note=request.form.get("note", "").strip()))
                db.session.commit()
                flash("Payment recorded.", "success")
                return redirect(url_for("payments"))
        return render_template("payments.html", payments=garage_query(Payment).order_by(Payment.paid_at.desc()).all(), customers=customers_list, jobs=jobs_list)

    @app.route("/reports")
    @login_required
    def reports():
        total = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter_by(garage_id=current_user.garage_id).scalar()
        return render_template("reports.html", total=total, payment_count=garage_query(Payment).count(), job_count=garage_query(RepairJob).count(), completed_count=garage_query(RepairJob).filter(RepairJob.status == "Completed").count())

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            name = request.form.get("garage_name", "").strip()
            if name:
                current_user.garage.name = name
                db.session.commit()
                flash("Garage settings saved.", "success")
                return redirect(url_for("settings"))
            flash("Garage name cannot be empty.", "error")
        return render_template("settings.html")

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="The page or record could not be found."), 404

    @app.errorhandler(400)
    def bad_request(_error):
        return render_template("error.html", code=400, message="The request was invalid."), 400

    with app.app_context():
        db.create_all()

    return app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "0") == "1")
