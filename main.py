# -----------------------------------
# 1. IMPORTS
# -----------------------------------
import os
import asyncio
import pandas as pd
import json
import re
import subprocess
import traceback
from enum import Enum
from datetime import datetime
from dotenv import load_dotenv
from browser_use import Agent, Browser, ChatOpenAI





# -----------------------------------
# 2. LOAD ENVIRONMENT VARIABLES
# -----------------------------------
load_dotenv()





# -----------------------------------
# 3. PATHS
# -----------------------------------
BASE_DIR               = os.path.dirname(os.path.abspath(__file__))
BLACKLIST_DOMAINS_PATH = os.path.join(BASE_DIR, "input/blacklist_domains/blacklist_domains.csv")
PORTALS_PATH           = os.path.join(BASE_DIR, "input/submission_company_domains/submission_company_domains.csv")
LOG_PATH               = os.path.join(BASE_DIR, "log/submission_log.csv")
PROMPTS_DIR            = os.path.join(BASE_DIR, "prompts")
VIDEO_DIR              = os.path.join(BASE_DIR, "screenshots/video/")
PICTURE_DIR            = os.path.join(BASE_DIR, "screenshots/picture/")





# -----------------------------------
# 4. CONFIGURATION
# -----------------------------------
SLEEP_IN_SECONDS       = 10
RETRY_SLEEP_IN_SECONDS = 40
MAX_AGENT_RETRIES      = 2





# -----------------------------------
# 5. HELPERS
# -----------------------------------

# prompt extraction from files
class PortalFile(Enum):
    GOOGLE   = "google_safe.txt"
    NETCRAFT = "netcraft.txt"
    SPAMHAUS = "spamhaus.txt"
    UNKNOWN  = "unknown"


# valid agent status option
class AgentStatus(Enum):
    SUCCESS         = "success"
    FAILED          = "failed"
    CAPTCHA_BLOCKED = "captcha_blocked"


# valid agent failer option
class AgentReason(Enum):
    CRASHED                      = "crashed"
    EMPTY_RESULT                 = "empty result"
    DETECTED_FROM_TEXT           = "detected from text"
    DUPLICATE_SUBMISSION         = "duplicate submission"
    CAPTCHA_DETECTED             = "captcha detected"
    LOGIN_REQUIRED               = "login required"
    QUOTA_EXCEEDED               = "quota exceeded"
    UNRECOGNIZED_OUTPUT          = "unrecognized_output"
    AGENT_FAILED_TO_START        = "agent failed to start"
    LLM_FAILED_AFTER_RETRIES     = "llm failed after retries"
    NEED_MANUAL_INTERVENTION     = "need manual intervention"
    AGENT_COMPLETED_SUCCESSFULLY = "agent completed successfully"
    SUBMITTED_SUCCESSFULLY       = "no error submitted successfully"


# current saved login details
class CredentialRetrieve(Enum):
    GOOGLE   = "GOOGLE"
    NETCRAFT = "NETCRAFT"
    SPAMHAUS = "SPAMHAUS"


# chrome session helper
def get_portal_name(url: str):
    url = url.lower()
    match True:
        case _ if "google" in url:
            return "google"
        case _ if "netcraft" in url:
            return "netcraft"
        case _ if "spamhaus" in url:
            return "spamhaus"
        case _:
            return "unknown"


# video/picture rename helper
def clean_domain(domain: str):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", domain)


# save Video + remove default browser-use placeholder
def trim_video(input_path, output_path, start_time=2):
    try:
        # check file duration before trimming
        probe = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", input_path
        ], capture_output=True, text=True)
        
        duration = float(probe.stdout.strip() or 0)
        
        # only trim if the video is longer than the start_time
        actual_start = start_time if duration > start_time + 1 else 0

        subprocess.run([
            "ffmpeg", "-y", "-i", input_path,
            "-ss", str(actual_start),
            "-vf", "setpts=PTS",
            "-af", "atempo=1.0",
            "-c", "copy", output_path
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as error:
        print(f"Video trim skipped or failed: {error}")


# save screenshot of successful submission
def extract_last_frame(video_path, image_path, seconds_from_end=2):
    try:
        subprocess.run([
            "ffmpeg",
            "-y",
            "-sseof", f"-{seconds_from_end}",
            "-i", video_path,
            "-update", "1",
            "-q:v", "1",
            image_path
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as error:
        print(f"Picture extraction failed: {error}")





# -----------------------------------
# 6. RETRIEVE LOGIN DETAILS
# -----------------------------------
def get_credentials(login: CredentialRetrieve):
    username = os.getenv(f"PORTAL_USERNAME_{login.value}_LOGIN", "")
    password = os.getenv(f"PORTAL_PASSWORD_{login.value}_PASSWORD", "")
    if not username or not password:
        raise ValueError(f"Missing credentials for {login.value}")
    return {
            "username": username,
            "password": password
            }





# -----------------------------------
# 7. DIRECTORY CHECK
# -----------------------------------
def ensure_dirs():
    os.makedirs(VIDEO_DIR  , exist_ok=True)
    os.makedirs(PICTURE_DIR, exist_ok=True)
    os.makedirs(PROMPTS_DIR, exist_ok=True)
    log_dir = os.path.dirname(LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)





# -----------------------------------
# 8. LOGGING RESULT
# -----------------------------------
def log_result(domain, site, outcome, error_message_or_reason_of_success_or_fail="", is_limitation=False):
    row = {
            "timestamp"               : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "domain"                  : domain,
            "site"                    : site,
            "outcome"                 : outcome,
            "error_message_or_reason" : error_message_or_reason_of_success_or_fail,
            "is_readme_limitation"    : "YES" if is_limitation else "NO",
            }
    df     = pd.DataFrame([row])
    exists = os.path.exists(LOG_PATH)
    df.to_csv(LOG_PATH, mode="a", header=not exists, index=False)





# -----------------------------------
# 9. PROMPT LOGIC
# -----------------------------------
def load_prompt(site_url, domain, url, category, description):

    # select prompt file of portal where we will submit blacklist domain
    match site_url:
        case s if "google" in s:
            portal = PortalFile.GOOGLE
            cred_type = CredentialRetrieve.GOOGLE
        case s if "netcraft" in s:
            portal = PortalFile.NETCRAFT
            cred_type = CredentialRetrieve.NETCRAFT
        case s if "spamhaus" in s:
            portal = PortalFile.SPAMHAUS
            cred_type = CredentialRetrieve.SPAMHAUS
        case _:
            portal = PortalFile.UNKNOWN
            cred_type = None


    # wrong prompt file selected
    if portal is PortalFile.UNKNOWN:
        print(f"URL not recognized in logic: {site_url}")
        return f"Go to {site_url} and report the domain {domain}."


    # prompt file selected now, extracting user details for that portal
    try:
        creds = get_credentials(cred_type) if cred_type else { "username": "", "password": "" }
        portal_user = creds["username"]
        portal_pass = creds["password"]
    except Exception as error:
        print(f"Credential error for {cred_type}: {error}")
        portal_user = ""
        portal_pass = ""


    # check prompt file path existence
    path = os.path.join(PROMPTS_DIR, portal.value)
    if not os.path.exists(path):
        print(f"Prompt file missing at {path}")
        return f"Go to {site_url} and report the domain {domain}."


    # read and return prompt file details
    with open(path, "r") as f:
        prompt = f.read()
    prompt = prompt.replace("{domain}", domain)\
            .replace("{url}", url)\
            .replace("{category}", category)\
            .replace("{description}", description)\
            .replace("{user}", portal_user)\
            .replace("{password}", portal_pass)\
            .replace("{portal}", site_url)
    return prompt





# -----------------------------------
# 10. PARSER LOGIC 
# -----------------------------------
def normalize_agent_output(raw_output: str):

    # raw agent output present or not
    if not raw_output:
        return { "status": AgentStatus.FAILED.value, "reason": AgentReason.EMPTY_RESULT.value }


    # convert raw agent output into string format and remove any leading and trailing spaces
    text = str(raw_output).strip()


    # parse the entire text as a JSON object immediately
    try:
        return json.loads(text)
    except:
        pass


    # Look for anything that mimicks JSON Object
    json_match = re.search(r'\{.*?\}', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except:
            pass


    # convert every text into lower-case
    lower = text.lower()


    # success scenario
    if any(x in lower for x in [
        "successfully submitted",
        "thank you for your submission",
        "report submitted",
        "confirmation message"
        ]):
        return {
                "status": AgentStatus.SUCCESS.value,
                "reason": AgentReason.DETECTED_FROM_TEXT.value
                }


    # failer scenario
    if any(x in lower for x in [
        "duplicate", 
        "already reported", 
        "recent submission", 
        "check back on it here"
        ]):
        return {
                "status": AgentStatus.FAILED.value,
                "reason": AgentReason.DUPLICATE_SUBMISSION.value
                }


    # captcha scenario
    if "captcha" in lower:
        return {
                "status": AgentStatus.CAPTCHA_BLOCKED.value,
                "reason": AgentReason.CAPTCHA_DETECTED.value
                }


    # login scenario
    if "login" in lower and "required" in lower:
        return {
                "status": AgentStatus.FAILED.value,
                "reason": AgentReason.LOGIN_REQUIRED.value
                }


    # token exhausted scenario
    if "resource_exhausted" in lower or "quota" in lower:
        return {
                "status": AgentStatus.FAILED.value,
                "reason": AgentReason.QUOTA_EXCEEDED.value
                }


    # fallback scenario
    return {
            "status": AgentStatus.FAILED.value,
            "reason": AgentReason.UNRECOGNIZED_OUTPUT.value
            }





# -----------------------------------
# 11. CAPTCHA HANDLER 
# -----------------------------------
async def handle_captcha():
    print("\nCAPTCHA detected!")
    print("Please solve it manually in the browser...")
    input("Press ENTER after solving CAPTCHA to continue...")





# -----------------------------------
# 12. AGENT EXECUTION LOGIC 
# -----------------------------------
async def run_submission(domain, portal_url, browser, url, category, description):

    # helper variables: initial status
    final_parsed = {
            "status": AgentStatus.FAILED.value,
            "reason": AgentReason.AGENT_FAILED_TO_START.value
            }
    agent_result = None
    success = False
    last_error = None
    

    # extract task
    task = load_prompt(portal_url,
                       domain,
                       url,
                       category,
                       description
                       )


    # initialize the llm
    # PAID: primary llm (OPENROUTER.AI - GOOGLE)
    primary_llm = ChatOpenAI(model                 = "google/gemini-3.1-pro-preview",
                             base_url              = "https://openrouter.ai/api/v1",
                             api_key               = os.getenv("OPENROUTER_API_KEY"),
                             max_completion_tokens = 2048,
                             default_headers       = {
                                 "HTTP-Referer": "http://localhost:3000",
                                 "X-Title"     : "Automation Blacklist Submission",
                                 }
                             )


    # PAID: backup llm (OPENROUTER.AI - GOOGLE)
    backup_llm = ChatOpenAI(model                 = "google/gemini-3.1-flash-lite-preview",
                            base_url              = "https://openrouter.ai/api/v1",
                            api_key               = os.getenv("OPENROUTER_API_KEY"),
                            max_completion_tokens = 2048,
                            default_headers       = {
                                "HTTP-Referer": "http://localhost:3000",
                                "X-Title"     : "Automation Blacklist Submission",
                                }
                            )


    # llm creation
    llm_tiers = [
            {"name": "Primary (Pro)", "llm": primary_llm},
            {"name": "Backup (Flash)", "llm": backup_llm},
    ]


    # selecting llm
    for tier in llm_tiers:

        # agent creation or process failed
        try:
            print(f"Attempting {tier['name']}...")
            agent = Agent(
                task=task,
                llm=tier["llm"],
                browser=browser,
                max_steps=7,
                max_history_items=6,
                use_vision=True
            )
            agent_result = await agent.run()
            await asyncio.sleep(2)
            success = True
            break
        except Exception as error:
            last_error = error
            error_msg = str(error).upper()
            if any(term in error_msg for term in ["402", "429", "RESOURCE_EXHAUSTED", "QUOTA"]):
                print(f"{tier['name']} hit a limit. Moving to next tier...")
                continue
            else:
                print(f"Critical error in {tier['name']}: {error}")
                raise error


    # all llm failed
    if not success:
        raise Exception(f"All LLM tiers exhausted. Final error: {last_error}")


    # agent run: started
    try:


        # agent run: attempts
        for attempt in range(MAX_AGENT_RETRIES):


            # extracted the final output
            try:
                raw_text = str(agent_result.final_result()) if hasattr(agent_result, 'final_result') else str(agent_result)
                final_parsed = normalize_agent_output(raw_text)
                print("Final Extracted Output:", final_parsed)
                break


            # error: resource exhausted
            except Exception as error:
                msg = str(error)
                print(f"Attempt {attempt + 1} failed: {msg}")
                if "RESOURCE_EXHAUSTED" in msg or "429" in msg:
                    print(f"Rate limit hit, waiting {RETRY_SLEEP_IN_SECONDS}s..")
                    await asyncio.sleep(RETRY_SLEEP_IN_SECONDS)
                else:
                    raise


        # agent run: failed
        else:
            log_result(
                    domain,
                    portal_url,
                    AgentStatus.FAILED.value,
                    AgentReason.LLM_FAILED_AFTER_RETRIES.value,
                    True
                    )
            return


        # helper variables: initial status
        status = str(final_parsed.get("status", "")).strip().lower()
        reason = str(final_parsed.get("reason", "")).strip().lower()


        # reason: explicit string check and conversion
        if not isinstance(reason, str):
            reason = str(reason)
        
        # extract result after agent run
        if agent_result and hasattr(agent_result, "all_results") and agent_result.all_results:
            last = agent_result.all_results[-1]


            # scenario: success check
            if last.is_done and last.success:
                status = AgentStatus.SUCCESS.value
                if reason == AgentReason.UNRECOGNIZED_OUTPUT.value:
                    reason = AgentReason.AGENT_COMPLETED_SUCCESSFULLY.value


           # scenario: captcha  check
            elif hasattr(last, "judgement") and last.judgement and getattr(last.judgement, "reached_captcha", False):
                status = AgentStatus.CAPTCHA_BLOCKED.value
                reason = AgentReason.CAPTCHA_DETECTED.value


        # scenario: agent run successful
        if status == AgentStatus.SUCCESS.value:
            reason = AgentReason.SUBMITTED_SUCCESSFULLY.value


        # status check: success
        if status == AgentStatus.SUCCESS.value or reason == "submitted":
            log_result(
                    domain,
                    portal_url,
                    AgentStatus.SUCCESS.value,
                    AgentReason.SUBMITTED_SUCCESSFULLY.value,
                    False
                    )


        # status check: captcha
        elif status == AgentStatus.CAPTCHA_BLOCKED.value or "captcha" in reason:
            await handle_captcha()
            log_result(
                    domain,
                    portal_url,
                    AgentReason.NEED_MANUAL_INTERVENTION.value,
                    AgentReason.CAPTCHA_DETECTED.value,
                    True
                    )


        # status check: login or manual or unrecognized output
        else:
            reason_lower = reason.lower()
            if not reason or reason == AgentReason.UNRECOGNIZED_OUTPUT.value:
                reason = AgentReason.AGENT_FAILED_TO_START.value
            is_limitation = any(x in reason_lower for x in [
                "login required",
                "manual"
                ])
            log_result(
                    domain,
                    portal_url,
                    AgentStatus.FAILED.value,
                    reason,
                    is_limitation
                    )


    # agent run: failed
    except Exception as error:
        msg = str(error)
        print(f"Error during agent run: {msg}")
        log_result(
                domain,
                portal_url,
                AgentStatus.FAILED.value,
                msg,
                True
                )





# -----------------------------------
# 13. MAIN FUNCTION
# -----------------------------------
async def main():

    # check for existence of all directories
    ensure_dirs()


    # check all input files
    try:
        portals = pd.read_csv(PORTALS_PATH)
        domains = pd.read_csv(BLACKLIST_DOMAINS_PATH)
    except FileNotFoundError as error:
        print(f"Input file missing: {error}")
        return


    # empty submission portal csv
    if portals.empty:
        print("No submission portals to process. PORTALS CSV is empty.")
        return


    # empty domain portal csv
    if domains.empty:
        print("No blacklist domains to process. DOMAINS CSV is empty.")
        return


    # main run loop
    try:


        # extract details from csv files
        for _, p in portals.iterrows():
            for _, d in domains.iterrows():


                # Start the agent process
                print(f"\nStarting to submit: {d['domain']} to {p['url']}")


                # browser-use configuration
                browser = Browser(headless=False,
                                  record_video_dir=VIDEO_DIR,
                                  record_video_size={"width": 1920, "height": 1080},
                                  args=["--disable-extensions"],
                                  disable_security=True,
                                  )


                # video direcrtory path
                video_files_before = set(os.listdir(VIDEO_DIR))


                # run the agent process
                try:
                    category = d.get("category")
                    if pd.isna(category):
                        category = ""
                    await run_submission(domain=d["domain"],
                                         portal_url=p["url"],
                                         browser=browser,
                                         url=d.get("url", d["domain"]),
                                         category=category,
                                         description=d.get("description", "Automated report submission"),
                                         )


                # agent crashed
                except Exception as error:
                    print(f"{AgentReason.CRASHED.value} inside run_submission: {error}")
                    traceback.print_exc()
                    log_result(d["domain"],
                               p["url"],
                               AgentReason.CRASHED.value,
                               str(error),
                               False
                               )


                # close the browser successfully
                finally:
                    if hasattr(browser, 'stop'):
                        await browser.stop()
                    elif hasattr(browser, 'close'):
                        await browser.close()


                # sleep for correctly selecting video and picture
                await asyncio.sleep(2)


                # renaming video and picture files: portal_domain_timestamp.mp4/png
                video_files_after = set(os.listdir(VIDEO_DIR))
                new_videos        = video_files_after - video_files_before
                portal_name       = get_portal_name(p["url"])
                clean_dom         = clean_domain(d["domain"])
                timestamp         = datetime.now().strftime("%d_%B_%Y_%I-%M%p")


                # extract details
                for vid in new_videos:
                    if vid.endswith(".mp4"):
                        input_path = os.path.join(VIDEO_DIR, vid)
                        output_name = f"{portal_name}_{clean_dom}_{timestamp}.mp4"
                        output_path = os.path.join(VIDEO_DIR, output_name)


                        # attempt Trim
                        print(f"Processing video: {vid}")
                        trim_video(input_path, output_path, 0)


                        # check if trim was successful
                        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                            try:
                                os.remove(input_path)
                                print(f"Trimmed and renamed successfully: {output_name}")
                            except Exception as e:
                                print(f"Could not remove original raw video: {e}")
                            final_video_path = output_path
                        

                        # fallback: if trim failed, rename the raw file so it's not lost or messy
                        else:
                            print(f"Warning: Trim failed for {vid}. Performing simple rename instead.")
                            try:
                                os.rename(input_path, output_path)
                                final_video_path = output_path
                            except Exception as e:
                                print(f"Rename fallback failed: {error}")
                                final_video_path = input_path

                        # 3. Extract screenshot from the final (renamed) video file
                        screenshot_name = f"{portal_name}_{clean_dom}_{timestamp}.png"
                        screenshot_path = os.path.join(PICTURE_DIR, screenshot_name)
                        extract_last_frame(final_video_path, screenshot_path, 2)

                        if os.path.exists(screenshot_path):
                            print(f"Screenshot saved: {screenshot_name}")


                # agent run delay
                print(f"Cooling down for {SLEEP_IN_SECONDS}s...\n")
                await asyncio.sleep(SLEEP_IN_SECONDS)


    # close the browser sucessfully
    finally:
        if 'browser' in locals() and hasattr(browser, 'stop'):
            await browser.stop()





# -----------------------------------
# 14. PROGRAM ENTRY
# -----------------------------------
if __name__ == "__main__":
    asyncio.run(main())
