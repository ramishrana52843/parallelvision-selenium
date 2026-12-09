import os
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service


@pytest.fixture(scope="session")
def base_url():
    return os.environ["BASE_URL"].rstrip("/")


@pytest.fixture(scope="session")
def browser(tmp_path_factory):
    options = webdriver.ChromeOptions()
    options.binary_location = os.environ["CHROME_BIN"]
    options.page_load_strategy = "eager"
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1440,1080")
    downloads = tmp_path_factory.mktemp("downloads")
    with webdriver.Chrome(
        options=options, service=Service(os.environ["CHROMEDRIVER"])
    ) as driver:
        driver.set_page_load_timeout(20)
        driver.execute_cdp_cmd(
            "Browser.setDownloadBehavior",
            {"behavior": "allow", "downloadPath": str(downloads)},
        )
        driver.downloads = downloads
        yield driver


@pytest.fixture
def driver(browser, base_url):
    browser.get(f"{base_url}/health")
    browser.delete_all_cookies()
    yield browser


def save_evidence(driver, name):
    artifacts = Path(os.environ.get("REPORT_DIR", "/reports"))
    artifacts.mkdir(parents=True, exist_ok=True)
    driver.save_screenshot(str(artifacts / f"{name}.png"))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    result = yield
    report = result.get_result()
    if report.when == "call" and report.failed and "driver" in item.funcargs:
        try:
            save_evidence(item.funcargs["driver"], report.nodeid.split("::")[-1])
        except Exception as exc:
            report.sections.append(("Screenshot", str(exc)))
