from src.exceptions.base import ApplicationException, ConflictError, UnauthorizedError, BadRequestError

class UserAlreadyExistsError(ConflictError):
    code = "user_already_exists"
    message = "Username or phone number already in use"

class InvalidCredentialsError(UnauthorizedError):
    code = "invalid_credentials"
    message = "Invalid username or password"

class InvalidTokenError(UnauthorizedError):
    code = "invalid_token"
    message = "Invalid token"

class TokenExpiredError(UnauthorizedError):
    code = "expired_token"
    message = "Expired token"

class InvalidRefreshTokenError(UnauthorizedError):
    code = "invalid_refresh_token"
    message = "Invalid or expired refresh token"

class InvalidPhoneTokenError(BadRequestError):
    code = "invalid_phone_token"
    message = "Invalid phone token"