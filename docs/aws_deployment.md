# Optional AWS Deployment Guide

> **Note**: Local simulation (`APP_MODE=LOCAL_SIMULATION`) is the default and requires **zero AWS credentials** and **zero cloud spending**. Only follow this guide if you explicitly want to deploy the sample serverless infrastructure to an AWS account.

## 1. Architecture Mapping

The AWS SAM template in [`infrastructure/template.yaml`](../infrastructure/template.yaml) provisions:

- **Amazon API Gateway (`AWS::Serverless::Api`)**: HTTP endpoint (`POST /process`) invoking the worker Lambda.
- **Amazon SQS (`AWS::SQS::Queue`)**: `RequestBufferQueue` + `RequestDeadLetterQueue` for buffered asynchronous processing.
- **AWS Lambda (`AWS::Serverless::Function`)**: Python 3.12 worker (`lambda_handler.py`) with `AutoPublishAlias: live` and initial `ProvisionedConcurrencyConfig`.
- **AWS Application Auto Scaling**: `ScalableTarget` (`lambda:function:ProvisionedConcurrency`) + `TargetTrackingScaling` policy using `LambdaProvisionedConcurrencyUtilization`.
- **Amazon CloudWatch**: Alarm on `ApproximateNumberOfMessagesVisible` for SQS queue depth.

## 2. Prerequisites & IAM Permissions

1. Install [AWS CLI](https://aws.amazon.com/cli/) and [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).
2. Configure IAM credentials (`aws configure`) with permissions for CloudFormation, S3 (SAM artifacts), API Gateway, Lambda, SQS, IAM (role creation), CloudWatch, and Application Auto Scaling.
3. Ensure the AWS service-linked role `AWSServiceRoleForApplicationAutoScaling_LambdaConcurrency` exists in your account (AWS creates this automatically when Application Auto Scaling for Lambda is first registered, or via `aws iam create-service-linked-role --aws-service-name lambda.application-autoscaling.amazonaws.com`).

## 3. Deployment Steps

```bash
cd infrastructure
cp samconfig.toml.example samconfig.toml
sam build
sam deploy --guided
```

After deployment completes, note the stack outputs (`WorkerFunctionName`, `SqsQueueUrl`, `ScalingResourceId`) and update your backend `.env` (never commit `.env` or expose keys to the frontend):

```env
APP_MODE=AWS_CLOUD
AWS_REGION=us-east-1
AWS_LAMBDA_FUNCTION_NAME=<WorkerFunctionName>
AWS_SQS_QUEUE_URL=<SqsQueueUrl>
AWS_SCALING_RESOURCE_ID=<ScalingResourceId>
```

## 4. Cost Warning

Enabling **Lambda Provisioned Concurrency** incurs continuous hourly charges per allocated GB-second even when idle, unlike purely on-demand Lambda invocations. Always delete the stack immediately after testing.

## 5. Cleanup Procedure

```bash
sam delete --stack-name intelligent-serverless-autoscaler
```

Verify in the AWS Console that the CloudFormation stack, SQS queues, Lambda function, and CloudWatch alarms are removed.
