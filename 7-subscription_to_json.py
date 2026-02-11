"""
06 - GQL Subscriptions with Speckle

This script demonstrates how to subscribe to real-time updates from a Speckle project ("project_id")
using GraphQL subscriptions over WebSocket.
"""

import asyncio
import json
import os
import time
from datetime import datetime
from dotenv import load_dotenv

# Speckle & GQL Dependencies
from gql import gql, Client
from gql.transport.websockets import WebsocketsTransport
from main import get_client

# Load environment variables
load_dotenv()

# Your Speckle token + Studio HB 01 Structural Model's project and object IDs
YOUR_TOKEN =  os.environ.get("SPECKLE_TOKEN")
PROJECT_ID = "08c875bbe4"
OBJECT_ID = "dfadf4939f67b128a70e155a4ce16967"


# -----------------------------------------------------------------------------------------------------------------------
# GENERATE REPORT
# -----------------------------------------------------------------------------------------------------------------------

def generate_json_report(client, project_id: str, object_id: str, version_message: str):
    # """
    # Downloads object data and saves a JSON file with a timestamp.
    # """
    print(f"   🔄 Starting data download for object: {object_id}...")

    # Query to fetch object data
    query = gql("""
    query GetObjectDataJSON($objectId: String!, $projectId: String!) {
        project(id: $projectId) {
            object(id: $objectId) {
                id
                speckleType
                data
                createdAt
            }
        }
    }
    """)

    variables = {
        "projectId": project_id,
        "objectId": object_id
    }
    
    try:
        # Execute query synchronously (blocks the loop briefly, but safe for reports)
        result = client.httpclient.execute(query, variable_values=variables)
        
        obj_data = result.get("project", {}).get("object", {})
        
        if not obj_data:
            print("   ⚠️ Error: No data found for this object.")
            return

        # Create report structure
        timestamp_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        
        report = {
            "report_generated_at": timestamp_str,
            "trigger_event": "New Version Commit",
            "commit_message": version_message,
            "project_id": project_id,
            "root_object_id": object_id,
            "speckle_type": obj_data.get("speckleType"),
            "model_properties": obj_data.get("data") # Here lies all the model info
        }

        # Define filename with Timestamp
        filename = f"report_update_{timestamp_str}.json"
        
        # Save file
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_file = os.path.join(script_dir, filename)
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)
            
        print(f"   ✅ REPORT GENERATED: {filename}")
        print("   " + "-" * 30)

    except Exception as e:
        print(f"   ❌ Error generating JSON report: {e}")


# -------------------------------------------------------------------------
# 2. SUBSCRIPTION AND MAIN LOOP (Logic from Script 1)
# -------------------------------------------------------------------------

# IMPORTANT NOTE: I modified the query to request 'referencedObject'.
# This is the ID we need to download the new data.
subscription_query = gql("""
    subscription ProjectVersionsUpdated($projectId: String!) {
        projectVersionsUpdated(id: $projectId) {
            id
            type
            version {
                id
                message
                createdAt
                referencedObject 
            }
        }
    }
""")

async def main_loop():
    # 1. Prepare HTTP client for downloads (used by the report generator)
    # This client authenticates via main.get_client() as in your original script
    http_client = get_client()
    
    # 2. Prepare WebSocket transport for listening
    transport = WebsocketsTransport(
        url="wss://app.speckle.systems/graphql",
        init_payload={"Authorization": f"Bearer {YOUR_TOKEN}"}
    )

    async with Client(transport=transport, fetch_schema_from_transport=False) as session:
        print(f"🔌 Connected to Speckle WebSocket")
        print(f"📡 Listening for changes in project: {PROJECT_ID}")
        print("   Waiting for new version... (Make a change in Speckle to test)")
        print("   Press Ctrl+C to stop.\n")

        try:
            async for result in session.subscribe(
                subscription_query,
                variable_values={"projectId": PROJECT_ID}
            ):
                print("\n🔔 EVENT DETECTED: Version Update")
                
                data = result.get("projectVersionsUpdated")
                
                # Check if the event type is 'CREATED' (a new version was pushed)
                if data and data.get('type') == 'CREATED':
                    version_info = data.get('version')
                    
                    # THIS IS WHERE THE MAGIC HAPPENS
                    # Extract the ID of the object containing the new geometry
                    new_object_id = version_info.get('referencedObject')
                    commit_msg = version_info.get('message')
                    
                    print(f"   Version message: {commit_msg}")
                    print(f"   New Object ID: {new_object_id}")
                    
                    # Call the report function immediately
                    if new_object_id:
                        generate_json_report(http_client, PROJECT_ID, new_object_id, commit_msg)
                    else:
                        print("   ⚠️ The version did not contain a Referenced Object ID.")
                
        except asyncio.CancelledError:
            print("\n👋 Subscription cancelled.")
        except Exception as e:
            print(f"\n❌ Connection error: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        print("\n👋 Script stopped by user.")