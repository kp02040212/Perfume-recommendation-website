"""실행 파일. PyCharm에서 이 파일을 열고 실행(▶) 버튼을 누르면 됩니다."""
import os

from dotenv import load_dotenv

load_dotenv()  # .env 파일의 API 키를 읽는다

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"브라우저에서 http://127.0.0.1:{port} 을 열어 주세요")
    app.run(host="0.0.0.0", port=port)
