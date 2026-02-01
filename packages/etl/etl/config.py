"""ETL Configuration - loads settings from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if it exists
env_path = Path(__file__).parent.parent / '.env'
if env_path.exists():
    load_dotenv(env_path)


class Config:
    """ETL Configuration settings."""

    # Database
    DB_HOST: str = os.getenv('DB_HOST', 'localhost')
    DB_PORT: int = int(os.getenv('DB_PORT', '5432'))
    DB_NAME: str = os.getenv('DB_NAME', 'companies')
    DB_USER: str = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD: str = os.getenv('DB_PASSWORD', 'postgres')

    # ETL
    DATA_DIR: Path = Path(os.getenv('DATA_DIR', '/home/mekopa/LT_companies_data'))
    CHUNK_SIZE: int = int(os.getenv('CHUNK_SIZE', '10000'))
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')

    # Country
    DEFAULT_COUNTRY: str = 'LT'

    @classmethod
    def get_db_url(cls) -> str:
        """Get PostgreSQL connection string."""
        return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"

    @classmethod
    def get_db_params(cls) -> dict:
        """Get database connection parameters for psycopg2."""
        return {
            'host': cls.DB_HOST,
            'port': cls.DB_PORT,
            'dbname': cls.DB_NAME,
            'user': cls.DB_USER,
            'password': cls.DB_PASSWORD,
        }


# File configurations with their specific settings
FILE_CONFIGS = {
    'JAR_IREGISTRUOTI.csv': {
        'delimiter': '|',
        'encoding': 'utf-8',
        'description': 'Master company registry',
    },
    'JAR_ADRESAI.csv': {
        'delimiter': '|',
        'encoding': 'utf-8',
        'description': 'Company addresses',
    },
    'daily-2025-10.csv': {
        'delimiter': ';',
        'encoding': 'utf-8-sig',  # UTF-8 with BOM
        'description': 'SODRA employment data',
    },
    'VMI_MokesciuMoketojas.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'Tax payer registry (VAT)',
    },
    'PelnoAtaskaita.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'Profit/Loss statements (vertical)',
    },
    'BalansoAtaskaita.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'Balance sheets (vertical)',
    },
    'JuridinisAsmuo_mapping.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'UUID to ja_kodas mapping',
    },
    'JAR_Kapitalas.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'Share capital',
    },
    'JADIS_Dalyviai.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'Shareholder counts',
    },
    'EVRK_klasifikatorius.csv': {
        'delimiter': ',',
        'encoding': 'utf-8',
        'description': 'EVRK activity codes',
    },
}
