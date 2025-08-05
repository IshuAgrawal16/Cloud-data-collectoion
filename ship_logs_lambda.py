import boto3
import datetime
import random

s3 = boto3.client('s3')
BUCKET_NAME = "ec2-log-bucket-example-123456"

def lambda_handler(event, context):
    today = datetime.datetime.utcnow().strftime('%Y-%m-%d')
    fake_logs = "\n".join([
        f"{today} ERROR UserID {random.randint(1000,9999)} failed to authenticate."
        for _ in range(50)
    ])
    key = f"logs/{today}-webapp.log"
    s3.put_object(Bucket=BUCKET_NAME, Key=key, Body=fake_logs.encode('utf-8'))
    return {"status": "shipped", "key": key}
