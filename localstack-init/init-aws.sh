#!/bin/bash
echo "=========== INITIALIZING AWS MOCK SERVICES ==========="

# Set default region
export AWS_DEFAULT_REGION=eu-west-1

echo "Creating S3 bucket: differentiated-offers-config..."
awslocal s3 mb s3://differentiated-offers-config

echo "Uploading configuration files to S3..."
# The configurations directory will be mounted at /opt/config inside the container
awslocal s3 cp /opt/config/scoring.yaml s3://differentiated-offers-config/scoring.yaml
awslocal s3 cp /opt/config/prompts.yaml s3://differentiated-offers-config/prompts.yaml
awslocal s3 cp /opt/config/guardrails.yaml s3://differentiated-offers-config/guardrails.yaml
awslocal s3 cp /opt/config/components.yaml s3://differentiated-offers-config/components.yaml

echo "Listing S3 objects in differentiated-offers-config:"
awslocal s3 ls s3://differentiated-offers-config --recursive

echo "Creating DB credentials in Secrets Manager..."
awslocal secretsmanager create-secret \
    --name "differentiated-offers/db-credentials" \
    --description "Local Database Connection Credentials" \
    --secret-string '{"username":"postgres","password":"postgres","host":"postgres","port":5432,"dbname":"differentiated_offers"}'

echo "Creating API keys in Secrets Manager..."
awslocal secretsmanager create-secret \
    --name "differentiated-offers/api-keys" \
    --description "Local API keys and integration tokens" \
    --secret-string '{"anthropic_api_key":"local-mock-key-12345","venus_token":"local-mock-venus-token-999"}'

echo "=========== AWS INITIALIZATION COMPLETE ==========="
