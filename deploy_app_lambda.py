import boto3
import time
import random

def lambda_handler(event, context):
    log_data = "\n".join([
        f"{time.strftime('%Y-%m-%d %H:%M:%S')} INFO User {i} visited /home"
        for i in range(10)
    ])
    with open("/tmp/webapp.log", "w") as f:
        f.write(log_data)
    return {"message": "App deployed, logs created."}
