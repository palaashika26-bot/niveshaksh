"""Create local staging credentials without overwriting an existing environment."""

from pathlib import Path
from secrets import token_hex


def main():
    target = Path(__file__).resolve().parents[2] / ".env.staging"
    try:
        with target.open("x", encoding="utf-8") as output:
            output.write(f"STAGING_POSTGRES_PASSWORD={token_hex(32)}\nSTAGING_SESSION_KEY={token_hex(32)}\n")
            output.write("STAGING_FRONTEND_ORIGIN=http://localhost:3000\nLLM_PROVIDER=ollama\n"
                         "LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M\nOCR_LANGUAGES=eng\n")
    except FileExistsError:
        print("Kept the existing .env.staging.")
    else:
        print("Created .env.staging for the local Compose project.")


if __name__ == "__main__":
    main()
