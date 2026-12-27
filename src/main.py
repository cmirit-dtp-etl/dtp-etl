from config import settings
import requests
from core.models import GibddResponseSchema

def main() -> any:
    resp = requests.get("http://xn--80a7adb.xn--90adear.xn--p1ai/opendataapi/v1/kartdtp/rows?pok=1&dat=12.2023&reg=1119", timeout=10)
    resp = requests.get("http://xn--80a7adb.xn--90adear.xn--p1ai/opendataapi/v1/kartdtp/rows?pok=1&dat=12.2023&reg=1119", timeout=10)
    resp.raise_for_status()
    validated = GibddResponseSchema.model_validate(resp.json())

    cards_as_dicts = [card.model_dump() for card in validated.info_dtp]
    print(cards_as_dicts[0])

if __name__ == "__main__":
    main()