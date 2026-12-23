# FastAPI Backend — Authentication & User Management

A RESTful backend application built with **FastAPI, Python, SQLAlchemy and SQLite**, featuring user management, JWT authentication, role-based authorization, password recovery and API rate limiting.

This project focuses on implementing secure authentication workflows and reliable database operations using practical backend development principles.

## Features

### User Management
- User registration.
- Retrieve individual user profiles.
- Retrieve all registered users (admin only).
- Update user information.
- Delete users (admin only).
- Duplicate email protection.
- Request validation using Pydantic.
- Password fields excluded from API responses.

### Authentication and Security
- JWT-based authentication using HS256.
- Access tokens and refresh tokens.
- Password hashing using bcrypt.
- Refresh-token rotation.
- Refresh-token revocation and logout.
- Token-version invalidation.
- Password change functionality.
- Role-based authorization for students and administrators.

### Password Recovery
- Forgot-password functionality.
- Password reset through email.
- SMTP email integration.
- Password reset token expiration and validation.
- Prevention of password reset token reuse.
- Existing sessions invalidated after password changes or resets.

### API Reliability
- SQLAlchemy transaction handling.
- Database rollback on SQLAlchemy errors.
- Appropriate HTTP status codes.
- Duplicate resource protection.
- Missing resource handling.
- Input validation and error handling.

### Rate Limiting

Sensitive endpoints are protected using SlowAPI.

| Endpoint | Rate limit |
|---|---|
| POST /login | 5 requests per minute |
| POST /forgot-password | 3 requests per hour |
| POST /reset-password | 5 requests per hour |

## Technologies Used

- Python 3.13
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- PyJWT
- bcrypt
- SlowAPI
- python-dotenv
- Uvicorn
- Gmail SMTP
- Postman

## Project Structure

```text
FastAPI-Project/
│
├── app/
│   ├── database/
│   │   └── connection.py
│   │
│   ├── models/
│   │   ├── user.py
│   │   ├── refresh_token.py
│   │   └── password_reset_token.py
│   │
│   ├── routers/
│   │   └── users.py
│   │
│   ├── schemas/
│   │   └── user.py
│   │
│   ├── services/
│   │   ├── auth.py
│   │   ├── email.py
│   │   └── password.py
│   │
│   ├── __init__.py
│   ├── limiter.py
│   └── main.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

Make sure you have:

- Python 3.13 or a compatible Python version.
- Git.
- Postman.
- A Gmail account with an appropriately configured App Password if you want to test email delivery.

### 1. Clone the repository

```bash
git clone https://github.com/Celia-joy/FastAPI-project.git
```

Navigate into the project:

```bash
cd FastAPI-project
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Configure your own values:

```env
SECRET_KEY=your_generated_secret_key
ALGORITHM=HS256

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_EMAIL=your_email@gmail.com
SMTP_APP_PASSWORD=your_gmail_app_password
```

Generate a strong secret key using:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Use your own SMTP credentials. Never commit your actual `.env` file.

### 5. Run the application

```bash
uvicorn app.main:app --reload
```

The application will be available at:

```text
http://127.0.0.1:8000
```

## API Endpoints

All endpoints are registered under the application router.

### General

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Welcome endpoint |

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/login` | Authenticate a user |
| POST | `/refresh` | Rotate refresh tokens |
| POST | `/logout` | Revoke a refresh token |
| POST | `/change-password` | Change authenticated user's password |

### Password Recovery

| Method | Endpoint | Description |
|---|---|---|
| POST | `/forgot-password` | Request a password reset |
| POST | `/reset-password` | Reset account password |

### User Management

| Method | Endpoint | Authorization |
|---|---|---|
| POST | `/users` | Public registration |
| GET | `/users` | Administrator |
| GET | `/users/{id}` | Account owner or administrator |
| PATCH | `/users/{id}` | Account owner or administrator |
| DELETE | `/users/{id}` | Administrator |

### Administration

| Method | Endpoint | Authorization |
|---|---|---|
| GET | `/admin/dashboard` | Administrator |

## Authentication

The application uses JWT bearer authentication.

Successful login returns an access token and a refresh token.

- Access tokens expire after 30 minutes.
- Refresh tokens expire after 7 days.
- Password reset tokens expire after 15 minutes.

Protected endpoints require an access token in the Authorization header:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

Refresh tokens are supplied in the request body to the relevant authentication endpoints.

## Database

The application uses SQLite with SQLAlchemy ORM.

The database connection is configured in:

```text
app/database/connection.py
```

The application initializes its database tables through SQLAlchemy metadata.

The local SQLite database is not included in the public repository.

## Testing

API endpoints were tested manually using Postman.

The tested scenarios included:

- Successful user registration.
- Duplicate email rejection.
- Successful authentication.
- Administrator authorization.
- Individual user retrieval.
- User updates.
- User deletion.
- Missing user handling.
- Invalid JWT rejection.
- Refresh-token rotation.
- Reuse of revoked refresh tokens.
- Password recovery.
- Request validation.
- Rate limiting.

## Security Considerations

- Passwords are hashed using bcrypt.
- JWT secrets and SMTP credentials are stored in environment variables.
- `.env` is excluded from Git.
- Local database files are excluded from Git.
- Refresh tokens are tracked and revocable.
- Token-version checks support access-token invalidation after password changes.
- Sensitive authentication endpoints have rate limits.
- User response schemas exclude password hashes.

## Future Improvements

Potential future enhancements include:

- Automated testing with Pytest.
- Database migrations using Alembic.
- Docker containerization.
- CI/CD integration with GitHub Actions.
- Structured application logging.
- Deployment to a cloud environment.

## Author

**Celia Joy**

Backend Development | Python | FastAPI | Database Management

GitHub: https://github.com/Celia-joy

---

*This project is part of my ongoing backend engineering learning and portfolio development journey.*