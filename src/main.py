from config import settings
from core.extract import DtpFetcher
from core.transform import DtpTransformer 
from core.load import DtpRepository
import psycopg
from datetime import date
from core.models import YearMonth
from core.service import ETLService

def main() -> any:
    print(settings.DEFAULT_IMPORT_MONTH)

if __name__ == "__main__":
    main()