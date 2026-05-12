import secrets
from datetime import datetime, timezone

from app.core.exceptions import CodeGenerationError, URLExpiredError, URLNotFoundError
from app.models.url import URL
from app.repositories.url_repo import URLRepository

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
CODE_LENGTH = 7


# Mã hóa base62 (0-9, a-z, A-Z) để tạo short code ngắn hơn từ ID tự tăng của DB.
def encode_base62(n: int) -> str:
    """Convert a positive integer to a base62 string."""
    chars: list[str] = []
    while n:
        chars.append(ALPHABET[n % 62])
        n //= 62
    return "".join(reversed(chars)) or ALPHABET[0]


# Mã hóa base62 ngược lại để lấy ID từ short code.
def _generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


class ShortenerService:
    """Business logic — gọi repo, không trực tiếp chạm DB."""

    def __init__(self, repo: URLRepository) -> None:
        self.repo = repo

    async def shorten(self, original_url: str) -> URL:
        existing = await self.repo.get_by_original_url(original_url)
        if existing:
            return existing

        for _ in range(3):
            code = _generate_code()
            if not await self.repo.get_by_code(code):
                break
        else:
            raise CodeGenerationError

        url = await self.repo.create(URL(short_code=code, original_url=original_url))
        await self.repo.commit()  # service quyết định transaction boundary
        return url

    async def resolve(self, short_code: str) -> URL:
        url = await self.repo.get_by_code(short_code)
        if not url or not url.is_active:
            raise URLNotFoundError
        if url.expires_at and url.expires_at < datetime.now(timezone.utc):
            raise URLExpiredError
        return url
