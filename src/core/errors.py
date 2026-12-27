class DomainError(Exception):
    """Базовая ошибка домена. Точки входа ловят её."""


class SourceError(DomainError):
    """Ошибка источника: HTTP, таймаут, парсинг/валидация ответа, статус API."""


class StorageError(DomainError):
    """Ошибка хранилища: БД, SQL, соединение."""