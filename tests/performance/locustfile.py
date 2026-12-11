import os

from locust import HttpUser, between, task

TOKEN = os.environ["ACCESS_TOKEN"]


class TasksUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def list_tasks(self) -> None:
        self.client.get(
            "/api/v1/tasks?limit=20", headers={"Authorization": f"Bearer {TOKEN}"}
        )
