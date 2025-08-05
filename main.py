import boto3
import time
import zipfile
import os
import json

REGION = "us-east-1"
KEY_NAME = "your-key-name"
SECURITY_GROUP_NAME = "webapp-sg"
INSTANCE_TYPE = "t2.micro"
AMI_ID = "ami-0c02fb55956c7d316"  # Amazon Linux 2 AMI (us-east-1)
BUCKET_NAME = "ec2-log-bucket-example-123456"
ROLE_NAME = "LambdaEC2S3AccessRole"
LAMBDA_ZIP_DEPLOY = "deploy_app_lambda.zip"
LAMBDA_ZIP_LOGS = "ship_logs_lambda.zip"

ec2 = boto3.client("ec2", region_name=REGION)
s3 = boto3.client("s3", region_name=REGION)
iam = boto3.client("iam")
lambda_client = boto3.client("lambda", region_name=REGION)
events = boto3.client("events", region_name=REGION)

def create_security_group():
    response = ec2.create_security_group(
        GroupName=SECURITY_GROUP_NAME,
        Description="Allow HTTP and SSH"
    )
    sg_id = response['GroupId']
    ec2.authorize_security_group_ingress(
        GroupId=sg_id,
        IpPermissions=[
            {
                "IpProtocol": "tcp",
                "FromPort": 22,
                "ToPort": 22,
                "IpRanges": [{"CidrIp": "0.0.0.0/0"}]
            },
            {
                "IpProtocol": "tcp",
                "FromPort": 80,
                "ToPort": 80,
                "IpRanges": [{"CidrIp": "0.0.0.0/0"}]
            }
        ]
    )
    return sg_id

def create_ec2_instance(sg_id):
    instance = ec2.run_instances(
        ImageId=AMI_ID,
        InstanceType=INSTANCE_TYPE,
        KeyName=KEY_NAME,
        MaxCount=1,
        MinCount=1,
        SecurityGroupIds=[sg_id],
        TagSpecifications=[
            {
                'ResourceType': 'instance',
                'Tags': [{'Key': 'Name', 'Value': 'WebAppEC2'}]
            }
        ]
    )
    instance_id = instance['Instances'][0]['InstanceId']
    print(f"EC2 Instance {instance_id} launched.")
    return instance_id

def create_s3_bucket():
    s3.create_bucket(Bucket=BUCKET_NAME)
    lifecycle_config = {
        "Rules": [
            {
                "ID": "LogArchiveRule",
                "Filter": {"Prefix": "logs/"},
                "Status": "Enabled",
                "Transitions": [
                    {"Days": 7, "StorageClass": "STANDARD_IA"},
                    {"Days": 90, "StorageClass": "DEEP_ARCHIVE"}
                ],
                "NoncurrentVersionTransitions": [],
            }
        ]
    }
    s3.put_bucket_lifecycle_configuration(
        Bucket=BUCKET_NAME,
        LifecycleConfiguration=lifecycle_config
    )
    print(f"S3 bucket {BUCKET_NAME} created with lifecycle rules.")

def create_iam_role():
    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole"
        }]
    }
    role = iam.create_role(
        RoleName=ROLE_NAME,
        AssumeRolePolicyDocument=json.dumps(trust_policy)
    )
    iam.attach_role_policy(
        RoleName=ROLE_NAME,
        PolicyArn="arn:aws:iam::aws:policy/AmazonEC2ReadOnlyAccess"
    )
    iam.attach_role_policy(
        RoleName=ROLE_NAME,
        PolicyArn="arn:aws:iam::aws:policy/AmazonS3FullAccess"
    )
    iam.attach_role_policy(
        RoleName=ROLE_NAME,
        PolicyArn="arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
    )
    time.sleep(10)
    return role["Role"]["Arn"]

def package_lambda(source_file, zip_file):
    with zipfile.ZipFile(zip_file, 'w') as zipf:
        zipf.write(source_file)

def create_lambda_function(zip_name, function_name, handler, role_arn):
    with open(zip_name, "rb") as f:
        code_bytes = f.read()
    lambda_client.create_function(
        FunctionName=function_name,
        Runtime="python3.9",
        Role=role_arn,
        Handler=handler,
        Code={'ZipFile': code_bytes},
        Timeout=300,
        MemorySize=128
    )
    print(f"Lambda {function_name} created.")

if __name__ == "__main__":
    sg_id = create_security_group()
    ec2_id = create_ec2_instance(sg_id)
    create_s3_bucket()
    role_arn = create_iam_role()

    package_lambda("deploy_app_lambda.py", LAMBDA_ZIP_DEPLOY)
    create_lambda_function(LAMBDA_ZIP_DEPLOY, "DeployWebApp", "deploy_app_lambda.lambda_handler", role_arn)

    package_lambda("ship_logs_lambda.py", LAMBDA_ZIP_LOGS)
    create_lambda_function(LAMBDA_ZIP_LOGS, "ShipLogsToS3", "ship_logs_lambda.lambda_handler", role_arn)
