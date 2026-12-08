from src.exceptions.base import ApplicationException, ConflictError, UnauthorizedError, BadRequestError, UnsupportedMediaTypeError, ContentTooLarge, NotFoundError, ForbiddenError

class InvalidTokenError(UnauthorizedError):
    code = "invalid_token"
    message = "Invalid token"

class ListingNotFoundError(NotFoundError):
    code = "listing_not_found"
    message = "Listing not found"

class InvalidImageError(BadRequestError):
    code = "invalid_image"
    message = "Invalid image. Please try again."

class NoFaceDetectedError(ApplicationException):
    code = "no_face_detected"
    message = "No face detected"

class FileTypeError(UnsupportedMediaTypeError):
    code = "invalid_file_type"
    message = "Only JPEG or PNG are allowed"

class FileSizeError(ContentTooLarge):
    code = "file_size_error"
    message = "Image exceeds the 5 MB limit"

class EmptyFileError(BadRequestError):
    code = "empty_file"
    message = "file can not be empty"

class InvalidListingStatusError(ConflictError):
    code = "invalid_listing_status"
    message = "This action is not allowed for the current listing status."