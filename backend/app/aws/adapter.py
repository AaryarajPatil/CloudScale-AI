from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.core.config import AppMode, settings


@dataclass
class AWSStatus:
    mode: str
    aws_configured: bool
    region: str
    function_name: str
    sqs_configured: bool
    scaling_configured: bool
    message: str


class AWSAdapter:
    """
    Optional AWS integration adapter separating real AWS operations from local simulation.

    In LOCAL_SIMULATION mode (default), no AWS SDK calls are made and no credentials
    are required. In AWS_CLOUD mode, explicit environment configuration and valid IAM
    credentials are required to interact with CloudWatch, SQS, and Application Auto Scaling.
    """

    def __init__(self) -> None:
        self.mode = settings.APP_MODE
        self.region = settings.AWS_REGION
        self.function_name = settings.AWS_LAMBDA_FUNCTION_NAME
        self.sqs_queue_url = settings.AWS_SQS_QUEUE_URL
        self.scaling_resource_id = settings.AWS_SCALING_RESOURCE_ID

    def is_aws_ready(self) -> bool:
        if self.mode != AppMode.AWS_CLOUD:
            return False
        return bool(self.function_name and self.region)

    def get_status(self) -> AWSStatus:
        if self.mode == AppMode.LOCAL_SIMULATION:
            return AWSStatus(
                mode=self.mode.value,
                aws_configured=False,
                region=self.region,
                function_name=self.function_name,
                sqs_configured=False,
                scaling_configured=False,
                message="Running in LOCAL_SIMULATION mode. No AWS credentials or cloud resources required.",
            )

        return AWSStatus(
            mode=self.mode.value,
            aws_configured=self.is_aws_ready(),
            region=self.region,
            function_name=self.function_name,
            sqs_configured=bool(self.sqs_queue_url),
            scaling_configured=bool(self.scaling_resource_id),
            message="AWS_CLOUD mode active."
            if self.is_aws_ready()
            else "AWS_CLOUD mode selected, but required AWS environment variables are missing.",
        )

    def _get_boto_client(self, service_name: str) -> Any:
        if self.mode != AppMode.AWS_CLOUD:
            raise RuntimeError("AWS client calls are disabled in LOCAL_SIMULATION mode.")
        import boto3  # Imported lazily so local mode has zero runtime dependency on boto3 sessions

        return boto3.client(service_name, region_name=self.region)

    def publish_predicted_concurrency_metric(self, predicted_concurrency: float) -> Optional[Dict[str, Any]]:
        """
        Publish custom predicted workload metric to Amazon CloudWatch.
        Only executes when APP_MODE=AWS_CLOUD.
        """
        if self.mode != AppMode.AWS_CLOUD:
            return None

        cw = self._get_boto_client("cloudwatch")
        return cw.put_metric_data(
            Namespace="IntelligentServerlessAutoscaler",
            MetricData=[
                {
                    "MetricName": "PredictedRequiredConcurrency",
                    "Dimensions": [{"Name": "FunctionName", "Value": self.function_name}],
                    "Value": float(predicted_concurrency),
                    "Unit": "Count",
                }
            ],
        )

    def update_provisioned_concurrency_target(
        self, min_capacity: int, max_capacity: int
    ) -> Optional[Dict[str, Any]]:
        """
        Update Application Auto Scaling scalable target bounds for Lambda Provisioned Concurrency.
        ResourceId format: function:<function-name>:<alias-name>
        """
        if self.mode != AppMode.AWS_CLOUD:
            return None
        if not self.scaling_resource_id:
            raise ValueError("AWS_SCALING_RESOURCE_ID is required to update Application Auto Scaling.")

        aas = self._get_boto_client("application-autoscaling")
        return aas.register_scalable_target(
            ServiceNamespace="lambda",
            ResourceId=self.scaling_resource_id,
            ScalableDimension="lambda:function:ProvisionedConcurrency",
            MinCapacity=int(min_capacity),
            MaxCapacity=int(max_capacity),
        )

    def get_sqs_queue_depth(self) -> Optional[int]:
        """Read ApproximateNumberOfMessages from Amazon SQS when AWS_CLOUD mode is active."""
        if self.mode != AppMode.AWS_CLOUD or not self.sqs_queue_url:
            return None

        sqs = self._get_boto_client("sqs")
        resp = sqs.get_queue_attributes(
            QueueUrl=self.sqs_queue_url,
            AttributeNames=["ApproximateNumberOfMessages"],
        )
        return int(resp.get("Attributes", {}).get("ApproximateNumberOfMessages", 0))
