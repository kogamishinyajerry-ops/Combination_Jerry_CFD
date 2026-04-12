import os
import json
import logging
from typing import Dict, Any, Optional

import requests

logger = logging.getLogger(__name__)

class NotionClient:
    """Lightweight wrapper for the Notion API."""
    
    BASE_URL = "https://api.notion.com/v1"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("Notion_API_KEY")
        if not self.api_key:
            raise ValueError("Notion_API_KEY environment variable is required.")
            
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json"
        }

    def _request(self, method: str, endpoint: str, data: dict = None) -> dict:
        url = f"{self.BASE_URL}/{endpoint}"
        response = requests.request(method, url, headers=self.headers, json=data)
        
        if not response.ok:
            error_msg = f"Notion API error ({response.status_code}): {response.text}"
            logger.error(error_msg)
            response.raise_for_status()
            
        return response.json()

    def create_database(self, parent_page_id: str, title: str, properties: dict) -> dict:
        """Create a new database under the parent page."""
        payload = {
            "parent": {
                "type": "page_id",
                "page_id": parent_page_id
            },
            "title": [
                {
                    "type": "text",
                    "text": {"content": title}
                }
            ],
            "properties": properties
        }
        return self._request("POST", "databases", data=payload)

    def query_database(self, database_id: str, filter_dict: dict = None) -> dict:
        """Query a database with optional filters."""
        payload = {"filter": filter_dict} if filter_dict else {}
        return self._request("POST", f"databases/{database_id}/query", data=payload)

    def update_page(self, page_id: str, properties: dict) -> dict:
        """Update properties of a page."""
        payload = {"properties": properties}
        return self._request("PATCH", f"pages/{page_id}", data=payload)

    def append_blocks(self, block_id: str, children: list) -> dict:
        """Append blocks to a page or block."""
        payload = {"children": children}
        return self._request("PATCH", f"blocks/{block_id}/children", data=payload)

    def get_page(self, page_id: str) -> dict:
        return self._request("GET", f"pages/{page_id}")

    def create_page(self, parent_page_id: str, title: str) -> dict:
        """Create a new page under the parent page."""
        payload = {
            "parent": {
                "type": "page_id",
                "page_id": parent_page_id
            },
            "properties": {
                "title": [
                    {
                        "type": "text",
                        "text": {"content": title}
                    }
                ]
            }
        }
        return self._request("POST", "pages", data=payload)
