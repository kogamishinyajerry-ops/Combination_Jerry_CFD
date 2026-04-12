import os
import sys
from dotenv import load_dotenv

# Add src to path
sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

def main():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    client = NotionClient()
    
    parent_id = "33cc6894-2bed-81cd-897b-f1d996ef177e"
    print(f"Creating root Control Tower Page under Jerry AI CFD OS ({parent_id})...")
    
    try:
        new_page = client.create_page(parent_page_id=parent_id, title="Combination_Jerry_CFD Control Tower")
        new_page_id = new_page["id"]
        new_page_url = new_page.get("url", "No URL")
        print(f"✅ Success! Created Control Tower Page: {new_page_id}")
        print(f"URL: {new_page_url}")
        
        # Now run setup_dbs to stamp the 7 databases inside this new page
        print("\nNow generating the 7 Control Tower databases inside the new page...")
        import setup_dbs
        # We need to hack sys.argv for the script since we're calling it programmatically
        sys.argv = ['setup_dbs.py', '--page', new_page_id]
        setup_dbs.main()
        
        print(f"\n🎉 All done! Control Tower initialized at: {new_page_url}")
        print("Please click the link and MANUALLY move it out to your workspace root.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()
