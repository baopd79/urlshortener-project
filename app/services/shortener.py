import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.url import URL

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
CODE_LENGTH = 7


def encode_base62(n: int) -> str:
    """Convert a positive integer to a base62 string."""
    chars: list[str] = []
    while n:
        chars.append(ALPHABET[n % 62])
        n //= 62
    return "".join(reversed(chars)) or ALPHABET[0]


def _generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


async def get_url_by_code(db: AsyncSession, short_code: str) -> URL | None:
    result = await db.execute(select(URL).where(URL.short_code == short_code))
    return result.scalar_one_or_none()


async def _get_url_by_original(db: AsyncSession, original_url: str) -> URL | None:
    result = await db.execute(
        select(URL).where(URL.original_url == original_url, URL.is_active.is_(True))
    )
    return result.scalar_one_or_none()


async def create_short_url(db: AsyncSession, original_url: str) -> URL:
    existing = await _get_url_by_original(db, original_url)
    if existing:
        return existing

    for _ in range(3):
        code = _generate_code()
        if not await get_url_by_code(db, code):
            break
    else:
        raise RuntimeError("Failed to generate a unique short code after 3 attempts")

    url = URL(short_code=code, original_url=original_url)
    db.add(url)
    await db.commit()
    await db.refresh(url)
    return url
