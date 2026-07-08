#!/usr/bin/env python3
import os
import platform
import subprocess
import sys

def detect_os() -> str:
    """
    Detects the host operating system.
    Returns:
        'Windows', 'Darwin' (macOS), 'Termux', or 'Linux'.
    """
    sys_name = platform.system()
    
    if sys_name == "Windows":
        return "Windows"
    elif sys_name == "Darwin":
        return "Darwin"
    elif sys_name == "Linux":
        if "TERMUX_VERSION" in os.environ or "/com.termux/" in os.environ.get("PREFIX", ""):
            return "Termux"
        return "Linux"
    
    return sys_name

def clear_screen() -> None:
    """
    Clears the terminal screen safely regardless of the host OS.
    """
    current_os = detect_os()
    
    try:
        sys.stdout.write("\033[H\033[2J")
        sys.stdout.flush()
    except Exception:
        pass

    try:
        if current_os == "Windows":
            os.system("cls")
        else:
            subprocess.run(["clear"], shell=False, check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        if current_os == "Windows":
            os.system("cls")
        else:
            os.system("clear")

def check_git_installed() -> bool:
    """
    Checks if Git is installed and accessible in the system PATH.
    """
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        return True
    except (subprocess.SubprocessError, FileNotFoundError):
        return False

def get_git_config(key: str) -> str:
    """
    Runs 'git config <key>' to retrieve value.
    Returns empty string if not configured.
    """
    try:
        result = subprocess.run(["git", "config", key], capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout.strip()
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    return ""

def set_git_config_global(key: str, value: str) -> None:
    """
    Saves a Git configuration key globally.
    """
    try:
        subprocess.run(["git", "config", "--global", key, value], check=True)
    except (subprocess.SubprocessError, FileNotFoundError) as e:
        print(f"Failed to set global configuration {key}: {e}", file=sys.stderr)

def configure_user_identity() -> None:
    """
    Checks if user.name and user.email exist globally.
    If not, prompts the user to input them and saves them globally.
    """
    user_name = get_git_config("user.name")
    user_email = get_git_config("user.email")
    
    if not user_name:
        print("Git 'user.name' is not configured.")
        name_input = input("Enter your global Git user.name: ").strip()
        while not name_input:
            name_input = input("Name cannot be empty. Enter your global Git user.name: ").strip()
        set_git_config_global("user.name", name_input)
        print(f"Successfully set global user.name to: {name_input}")
    else:
        print(f"Git user.name found: {user_name}")

    if not user_email:
        print("Git 'user.email' is not configured.")
        email_input = input("Enter your global Git user.email: ").strip()
        while not email_input:
            email_input = input("Email cannot be empty. Enter your global Git user.email: ").strip()
        set_git_config_global("user.email", email_input)
        print(f"Successfully set global user.email to: {email_input}")
    else:
        print(f"Git user.email found: {user_email}")

def init_git_repo() -> None:
    """
    Checks if a .git folder exists in the current directory.
    If not, initializes it and sets the default branch to 'main'.
    """
    if not os.path.isdir(".git"):
        print("No .git folder detected. Initializing new Git repository...")
        try:
            try:
                subprocess.run(["git", "init", "-b", "main"], check=True)
                print("Initialized Git repository with default branch 'main'.")
            except subprocess.CalledProcessError:
                subprocess.run(["git", "init"], check=True)
                subprocess.run(["git", "checkout", "-b", "main"], check=True)
                print("Initialized Git repository and changed branch to 'main'.")
        except (subprocess.SubprocessError, FileNotFoundError) as e:
            print(f"Failed to initialize Git repository: {e}", file=sys.stderr)
    else:
        print("Existing .git repository detected.")

def run_setup_checks() -> None:
    """
    Runs automated checks for Git installation, configuration, and repository status.
    """
    print("--- Running Setup Checks ---")
    if not check_git_installed():
        print("Error: Git is not installed or not found in system PATH.", file=sys.stderr)
        sys.exit(1)
    
    configure_user_identity()
    init_git_repo()
    print("--- Setup Checks Complete ---\n")

def generate_commit_message() -> str:
    """
    Stages changes using 'git add .', captures the cached diff,
    and calls Gemini to generate a sharp, 1-sentence commit message.
    Offers to automatically commit the staged files.
    """
    print("\n--- Staging Changes (git add .) ---")
    try:
        subprocess.run(["git", "add", "."], check=True)
    except subprocess.SubprocessError as e:
        print(f"Error staging files: {e}", file=sys.stderr)
        return ""

    print("--- Capturing Cached Diff (git diff --cached) ---")
    try:
        result = subprocess.run(["git", "diff", "--cached"], capture_output=True, text=True, check=True)
        diff_text = result.stdout
    except subprocess.SubprocessError as e:
        print(f"Error reading diff: {e}", file=sys.stderr)
        return ""

    if not diff_text.strip():
        print("No staged changes detected. Ensure you have modified tracked or untracked files.")
        return ""

    # Print a clean, formatted list of staged changes
    try:
        status_result = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True)
        # Filters to find staged files (typically start with A, M, D, R, etc., in the first column)
        staged_files = [line.strip() for line in status_result.stdout.splitlines() if line and not line.startswith(' ')]
        if staged_files:
            print("\nStaged Changes:")
            for item in staged_files:
                print(f"  {item}")
    except subprocess.SubprocessError:
        pass

    # Print a truncated preview of the diff to avoid terminal flooding
    diff_lines = diff_text.splitlines()
    max_preview_lines = 20
    
    print("\nDiff Preview:")
    print("=" * 60)
    if len(diff_lines) <= max_preview_lines:
        print(diff_text)
    else:
        print("\n".join(diff_lines[:max_preview_lines]))
        print(f"\n... [{len(diff_lines) - max_preview_lines} more lines of diff truncated to avoid flooding terminal] ...")
    print("=" * 60)

    # Check for GEMINI_API_KEY env variable
    api_key = os.environ.get("GEMINI_API_KEY")
    msg = ""
    
    if not api_key:
        print("\n[AI Info] GEMINI_API_KEY environment variable is missing.")
        print("[AI Info] Skipping Gemini API call.")
        manual_choice = input("Would you like to write a commit message manually? (y/n): ").strip().lower()
        if manual_choice in ('y', 'yes'):
            msg = input("Enter commit message: ").strip()
            while not msg:
                msg = input("Commit message cannot be empty. Enter commit message: ").strip()
    else:
        print("\nGenerating commit message with gemini-2.5-flash...")
        try:
            from google import genai
            client = genai.Client()
            
            prompt = (
                "You are an expert software development assistant. Review the following git diff and "
                "generate a sharp, concise, 1-sentence Git commit message describing the changes. "
                "Do not include any formatting (such as markdown code blocks), prefix (like 'commit:'), "
                "or conversational filler. Output only the commit message itself.\n\n"
                f"{diff_text}"
            )
            
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            msg = response.text.strip()
            print(f"\nGenerated AI Commit Message:\n>>> {msg}")
        except Exception as e:
            print(f"Failed to call Gemini API: {e}", file=sys.stderr)
            manual_choice = input("Would you like to write a commit message manually? (y/n): ").strip().lower()
            if manual_choice in ('y', 'yes'):
                msg = input("Enter commit message: ").strip()
                while not msg:
                    msg = input("Commit message cannot be empty. Enter commit message: ").strip()

    if msg:
        commit_choice = input("\nWould you like to commit these changes now? (y/n): ").strip().lower()
        if commit_choice in ('y', 'yes'):
            try:
                subprocess.run(["git", "commit", "-m", msg], check=True)
                print("Successfully committed changes!")
                return msg
            except subprocess.SubprocessError as e:
                print(f"Failed to commit changes: {e}", file=sys.stderr)
        else:
            print("Commit cancelled.")
    
    return msg

def setup_remote_and_push(remote_url: str = None) -> bool:
    """
    Automates linking a remote GitHub repository and pushing the local commits.
    """
    if not remote_url:
        print("\n--- GitHub Upload Automation ---")
        remote_url = input("Enter your GitHub repository URL (e.g. https://github.com/username/repo.git): ").strip()
        if not remote_url:
            print("No URL provided. Skipping GitHub upload.")
            return False

    # Check if a remote named 'origin' already exists
    try:
        remotes_check = subprocess.run(["git", "remote"], capture_output=True, text=True, check=True)
        has_origin = "origin" in remotes_check.stdout.split()
    except subprocess.SubprocessError:
        has_origin = False

    try:
        if has_origin:
            print(f"Updating existing 'origin' remote URL to: {remote_url}")
            subprocess.run(["git", "remote", "set-url", "origin", remote_url], check=True)
        else:
            print(f"Adding new remote 'origin': {remote_url}")
            subprocess.run(["git", "remote", "add", "origin", remote_url], check=True)

        print("Pushing committed changes to GitHub (main branch)...")
        subprocess.run(["git", "push", "-u", "origin", "main"], check=True)
        print("\nSuccessfully uploaded to GitHub!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\nFailed to push to GitHub: {e}", file=sys.stderr)
        return False

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--test-ai":
        # Run test mode for the AI Code Tracker
        print("Running AI Code Tracker Demo...")
        generate_commit_message()
        sys.exit(0)

    if len(sys.argv) > 1 and sys.argv[1] == "--push":
        # Run push automation mode
        setup_remote_and_push()
        sys.exit(0)

    current_os = detect_os()
    print(f"Host OS: {current_os}")
    
    # Run the setup checks
    run_setup_checks()
    
    # Run AI Staging/Committing
    print("\n--- Running AI Code Tracker ---")
    generate_commit_message()
    
    # Prompt user to automatically link/push to GitHub
    push_choice = input("\nWould you like to configure GitHub remote and push your code now? (y/n): ").strip().lower()
    if push_choice in ('y', 'yes'):
        setup_remote_and_push()
    else:
        input("\nPress Enter to clear the screen...")
        clear_screen()
        print("Screen cleared successfully!")

if __name__ == "__main__":
    main()
