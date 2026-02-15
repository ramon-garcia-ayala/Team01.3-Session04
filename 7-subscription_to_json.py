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
PROJECT_ID = "3d70848e9c"  
OBJECT_ID = "dfadf4939f67b128a70e155a4ce16967"  


# -----------------------------------------------------------------------------------------------------------------------
# 1. GENERATE REPORT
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

# Define the subscription query
subscription_query = gql("""
    subscription ProjectVersionsUpdated($projectId: String!) {
        projectVersionsUpdated(id: $projectId) {
            id
            modelId
            type
            version {
                id
                message
                createdAt
            }
        }
    }
""")

async def subscribe_to_project_updates():
    """
    Subscribe to project version updates using WebSocket
    """
    # Create WebSocket transport with authentication
    transport = WebsocketsTransport(
        url="wss://app.speckle.systems/graphql",
        init_payload={
            "Authorization": f"Bearer {YOUR_TOKEN}"
        }
    )
    
    # Create a GraphQL client
    client = Client(
        transport=transport,
        fetch_schema_from_transport=False,
    )
    
    try:
        async with client as session:
            print(f"🔌 Connected to Speckle WebSocket")
            print(f"📡 Listening for updates on project: {PROJECT_ID}")
            print("Press Ctrl+C to stop\n")
            
            try:
                # Subscribe to the query
                async for result in session.subscribe(
                    subscription_query,
                    variable_values={"projectId": PROJECT_ID}
                ):
                    print("=" * 50)
                    print("📦 New Update Received!")
                    print("=" * 50)
                    
                    data = result.get("projectVersionsUpdated")
                    if data:
                        print(f"ID: {data.get('id')}")
                        print(f"Model ID: {data.get('modelId')}")
                        print(f"Type: {data.get('type')}")
                        
                        version = data.get('version')
                        if version:
                            print(f"\nVersion Details:")
                            print(f"  - Version ID: {version.get('id')}")
                            print(f"  - Message: {version.get('message')}")
                            print(f"  - Created At: {version.get('createdAt')}")
                        
                        print("\n")
                        
                        # 🆕 Generate JSON backup when update received
                        speckle_client = get_client()
                        version_message = version.get('message', 'No message') if version else 'Update'
                        generate_json_report(speckle_client, PROJECT_ID, OBJECT_ID, version_message)
                    
            except asyncio.CancelledError:
                print("\n\n👋 Subscription cancelled")
                raise
            except KeyboardInterrupt:
                print("\n\n👋 Subscription stopped by user")
                raise
            
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        # Ensure transport is properly closed
        await transport.close()
        print("🔌 Connection closed properly")

if __name__ == "__main__":
    # Run the subscription
    asyncio.run(subscribe_to_project_updates())
