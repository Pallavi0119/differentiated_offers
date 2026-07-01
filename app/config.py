import os
import boto3
import yaml

# Load environment variables
USE_LOCALSTACK = os.getenv("USE_LOCALSTACK", "true").lower() == "true"
AWS_ENDPOINT_URL = os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566")
AWS_DEFAULT_REGION = os.getenv("AWS_DEFAULT_REGION", "eu-west-1")
CONFIG_BUCKET_NAME = os.getenv("CONFIG_BUCKET_NAME", "differentiated-offers-config")
MOCK_AGENT_RESPONSES = os.getenv("MOCK_AGENT_RESPONSES", "true").lower() == "true"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/differentiated_offers")

# Setup boto3 clients
def get_s3_client():
    if USE_LOCALSTACK:
        return boto3.client(
            "s3",
            endpoint_url=AWS_ENDPOINT_URL,
            aws_access_key_id="mock",
            aws_secret_access_key="mock",
            region_name=AWS_DEFAULT_REGION
        )
    return boto3.client("s3")

def get_secrets_client():
    if USE_LOCALSTACK:
        return boto3.client(
            "secretsmanager",
            endpoint_url=AWS_ENDPOINT_URL,
            aws_access_key_id="mock",
            aws_secret_access_key="mock",
            region_name=AWS_DEFAULT_REGION
        )
    return boto3.client("secretsmanager")

# Helper to load YAML config from S3 bucket
def load_s3_config(filename: str) -> dict:
    s3 = get_s3_client()
    try:
        response = s3.get_object(Bucket=CONFIG_BUCKET_NAME, Key=filename)
        content = response["Body"].read().decode("utf-8")
        return yaml.safe_load(content)
    except Exception as e:
        print(f"Error loading {filename} from S3 bucket: {e}")
        # Fallback to local if S3 fails
        local_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", filename)
        if os.path.exists(local_path):
            with open(local_path, "r") as f:
                return yaml.safe_load(f)
        raise e
