import speedtest

def check_internet_speed():
    """Checks download & upload speed and returns the results."""
    try:
        st = speedtest.Speedtest()  # Correct way to call the class
        st.get_best_server()
        download_speed = st.download() / 1_000_000  # Convert to Mbps
        upload_speed = st.upload() / 1_000_000      # Convert to Mbps

        result = {
            "download_speed": f"{download_speed:.2f} Mbps",
            "upload_speed": f"{upload_speed:.2f} Mbps"
        }

        print(f"✅ Download Speed: {result['download_speed']}")
        print(f"✅ Upload Speed: {result['upload_speed']}")
        return result  # Returns data for AI logging

    except Exception as e:
        print(f"❌ Error checking internet speed: {e}")
        return None
