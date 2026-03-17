import os
import requests

def download_flags():
    flags_dir = os.path.join(os.path.dirname(__file__), "flags")
    if not os.path.exists(flags_dir):
        os.makedirs(flags_dir)
        print(f"Created directory: {flags_dir}")

    codes = {
        "EUR": "eu",
        "USD": "us",
        "GBP": "gb",
        "CAD": "ca",
        "CHF": "ch",
        "JPY": "jp",
        "AUD": "au"
    }

    for currency, code in codes.items():
        url = f"https://flagcdn.com/24x18/{code}.png"
        file_path = os.path.join(flags_dir, f"{code}.png")
        
        try:
            print(f"Downloading {currency} flag from {url}...")
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                with open(file_path, 'wb') as f:
                    with open(file_path, 'wb') as f:
                        f.write(response.content)
                print(f"Saved to {file_path}")
            else:
                print(f"Failed to download {currency} flag (Status: {response.status_code})")
        except Exception as e:
            print(f"Error downloading {currency} flag: {e}")

if __name__ == "__main__":
    download_flags()
