from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.domain.models import Project
from app.repositories.projects import ConcurrentProjectUpdate, ProjectNotFound


class DynamoDBProjectRepository:
    """DynamoDB document adapter with optimistic project-version checks."""

    def __init__(
        self,
        table_name: str,
        region_name: str | None = None,
        dynamodb_resource: Any | None = None,
    ) -> None:
        resource = dynamodb_resource or boto3.resource("dynamodb", region_name=region_name)
        self.table = resource.Table(table_name)

    def save(self, project: Project) -> Project:
        item = {
            "project_id": project.id,
            "document": project.model_dump_json(),
            "status": project.status.value,
            "updated_at": project.updated_at.isoformat(),
            "version": project.version,
        }
        try:
            self.table.put_item(
                Item=item,
                ConditionExpression=(
                    "attribute_not_exists(project_id)" if project.version == 1 else "#version = :previous_version"
                ),
                **({} if project.version == 1 else {"ExpressionAttributeNames": {"#version": "version"},
                    "ExpressionAttributeValues": {":previous_version": project.version - 1}}),
            )
        except ClientError as exception:
            if exception.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise ConcurrentProjectUpdate(project.id) from exception
            raise
        return project

    def get(self, project_id: str) -> Project:
        response = self.table.get_item(Key={"project_id": project_id}, ConsistentRead=True)
        item = response.get("Item")
        if item is None:
            raise ProjectNotFound(project_id)
        return Project.model_validate_json(item["document"])

    def list(self) -> list[Project]:
        items: list[dict[str, Any]] = []
        response = self.table.scan(ProjectionExpression="document, updated_at")
        items.extend(response.get("Items", []))
        while "LastEvaluatedKey" in response:
            response = self.table.scan(
                ProjectionExpression="document, updated_at",
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response.get("Items", []))
        items.sort(key=lambda item: item["updated_at"], reverse=True)
        return [Project.model_validate_json(item["document"]) for item in items]


    def delete(self, project_id: str, version: int) -> None:
        try:
            self.table.delete_item(Key={"project_id": project_id},
                ConditionExpression="#version = :version",
                ExpressionAttributeNames={"#version": "version"},
                ExpressionAttributeValues={":version": version})
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise ConcurrentProjectUpdate(project_id) from error
            raise
