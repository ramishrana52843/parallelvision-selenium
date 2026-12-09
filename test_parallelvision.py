import json
import struct
import uuid
import zlib
from urllib.parse import parse_qs, urlparse

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from conftest import save_evidence


PASSWORD = "Pipeline Test 43!"
SUBMIT = "form button[type=submit]"
LOGOUT = "form[action='/logout'] button"
RESULTS = "#image-grid .image-card"


def find(driver, selector):
    return driver.find_element(By.CSS_SELECTOR, selector)


def visible(driver, selector):
    return WebDriverWait(driver, 12).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, selector))
    )


def expect_text(driver, selector, text):
    WebDriverWait(driver, 12).until(
        EC.text_to_be_present_in_element((By.CSS_SELECTOR, selector), text)
    )


def open_page(driver, base_url, path):
    driver.get(base_url + path)


def expect_path(driver, path):
    WebDriverWait(driver, 12).until(
        lambda browser: urlparse(browser.current_url).path == path
    )


def register(driver, base_url, email, confirm=PASSWORD):
    open_page(driver, base_url, "/register")
    find(driver, "#email").send_keys(email)
    find(driver, "#password").send_keys(PASSWORD)
    find(driver, "#confirm").send_keys(confirm)
    find(driver, SUBMIT).click()


def login(driver, email, password=PASSWORD):
    find(driver, "#email").send_keys(email)
    find(driver, "#password").send_keys(password)
    find(driver, SUBMIT).click()


def select_images(driver, *images):
    find(driver, "#file-input").send_keys("\n".join(map(str, images)))


def select_filter(driver, name):
    find(driver, f"[data-filter='{name}'] .filter-name").click()


def click_in_view(driver, element):
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", element
    )
    element.click()


def launch(driver):
    click_in_view(driver, find(driver, "#run-btn"))


@pytest.fixture
def email():
    return f"selenium-{uuid.uuid4().hex}@example.test"


@pytest.fixture
def signed_in(driver, base_url, email):
    register(driver, base_url, email)
    expect_path(driver, "/")
    expect_text(driver, ".user-email", email)
    save = find(driver, "#save-toggle")
    if save.is_selected():
        click_in_view(driver, find(driver, "#cloud-save .cs-text"))
        assert not save.is_selected()
        driver.execute_script("window.scrollTo({top: 0, behavior: 'instant'})")
    return driver


@pytest.fixture
def images(tmp_path):
    def chunk(name, data):
        checksum = zlib.crc32(name + data)
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", checksum)

    signature = b"\x89PNG\r\n\x1a\n"
    header = struct.pack(">IIBBBBB", 40, 24, 8, 2, 0, 0, 0)
    result = []
    for filename, color in [("orange.png", (220, 86, 35)), ("blue.png", (10, 110, 210))]:
        path = tmp_path / filename
        pixels = (b"\x00" + bytes(color) * 40) * 24
        path.write_bytes(
            signature + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")
        )
        result.append(path)
    return result


def test_guest_is_redirected_to_login(driver, base_url):
    open_page(driver, base_url, "/")
    expect_path(driver, "/login")
    assert parse_qs(urlparse(driver.current_url).query)["next"] == ["/"]
    assert visible(driver, "h2").text == "LOG IN"


def test_gallery_requires_login(driver, base_url):
    open_page(driver, base_url, "/gallery")
    expect_path(driver, "/login")
    assert parse_qs(urlparse(driver.current_url).query)["next"] == ["/gallery"]


def test_login_links_to_registration(driver, base_url):
    open_page(driver, base_url, "/login")
    find(driver, ".alt a").click()
    expect_path(driver, "/register")
    assert visible(driver, "h2").text == "CREATE ACCOUNT"


def test_registration_opens_processor(driver, base_url, email):
    register(driver, base_url, email)
    expect_path(driver, "/")
    assert visible(driver, "h1").text == "PARALLEL VISION"
    assert find(driver, ".user-email").text == email


def test_registration_rejects_mismatched_passwords(driver, base_url, email):
    register(driver, base_url, email, confirm="A different password")
    expect_path(driver, "/register")
    expect_text(driver, ".flash.error", "Passwords do not match.")


def test_registration_rejects_duplicate_email(signed_in, base_url, email):
    find(signed_in, LOGOUT).click()
    register(signed_in, base_url, email)
    expect_text(signed_in, ".flash.error", "That email is already registered.")


def test_login_rejects_wrong_password(signed_in, email):
    find(signed_in, LOGOUT).click()
    expect_path(signed_in, "/login")
    login(signed_in, email, "Not the account password")
    expect_text(signed_in, ".flash.error", "Invalid email or password.")


def test_existing_account_can_sign_in(signed_in, email):
    find(signed_in, LOGOUT).click()
    expect_path(signed_in, "/login")
    login(signed_in, email)
    expect_path(signed_in, "/")
    expect_text(signed_in, ".user-email", email)


def test_login_returns_user_to_requested_gallery(signed_in, base_url, email):
    find(signed_in, LOGOUT).click()
    expect_path(signed_in, "/login")
    open_page(signed_in, base_url, "/gallery")
    expect_path(signed_in, "/login")
    assert parse_qs(urlparse(signed_in.current_url).query)["next"] == ["/gallery"]
    login(signed_in, email)
    expect_path(signed_in, "/gallery")
    assert "My Cloud Gallery" in signed_in.title


def test_logout_clears_session(signed_in, base_url):
    find(signed_in, LOGOUT).click()
    expect_path(signed_in, "/login")
    open_page(signed_in, base_url, "/")
    expect_path(signed_in, "/login")


def test_gallery_opens_empty_and_returns_to_processor(signed_in):
    find(signed_in, ".gallery-cta").click()
    expect_path(signed_in, "/gallery")
    assert visible(signed_in, ".s3-hero-count strong").text == "0"
    assert visible(signed_in, ".empty").text
    find(signed_in, "nav a").click()
    expect_path(signed_in, "/")


def test_mysql_is_available_to_authenticated_user(signed_in, base_url):
    open_page(signed_in, base_url, "/status")
    status = json.loads(visible(signed_in, "pre").text)
    assert status["database"] == {"ok": True, "engine": "mysql"}


def test_worker_slider_updates_pool(signed_in):
    find(signed_in, "#worker-slider").send_keys(Keys.END)
    expect_text(signed_in, "#stat-workers", "8")
    assert find(signed_in, "#worker-count-display").text == "8"
    assert len(signed_in.find_elements(By.CSS_SELECTOR, ".worker-node")) == 8


def test_blur_controls_appear_with_default_radius(signed_in):
    select_filter(signed_in, "blur")
    assert visible(signed_in, "#fp-blur-radius").get_attribute("value") == "3"
    select_filter(signed_in, "blur")
    assert not signed_in.find_elements(By.CSS_SELECTOR, "#fp-blur-radius")


def test_selected_image_can_be_removed(signed_in, images):
    select_images(signed_in, images[0])
    assert visible(signed_in, ".file-chip-name").text == images[0].name
    find(signed_in, ".remove-btn").click()
    assert not signed_in.find_elements(By.CSS_SELECTOR, ".file-chip")


def test_processing_requires_an_image(signed_in):
    launch(signed_in)
    expect_text(signed_in, "#toast.error.show", "Upload at least one image!")


def test_processing_requires_an_operation(signed_in, images):
    select_images(signed_in, images[0])
    launch(signed_in)
    expect_text(signed_in, "#toast.error.show", "Select at least one filter or augmentation!")


def test_corrupted_image_reports_validation_error(signed_in, tmp_path):
    path = tmp_path / "corrupted.png"
    path.write_bytes(b"This file has no PNG data.")
    select_images(signed_in, path)
    select_filter(signed_in, "grayscale")
    launch(signed_in)
    expect_text(signed_in, "#toast.error.show", "'corrupted.png' is not a valid image file.")


def test_batch_results_and_worker_activity_are_displayed(signed_in, images):
    select_images(signed_in, *images)
    select_filter(signed_in, "grayscale")
    launch(signed_in)
    WebDriverWait(signed_in, 18).until(
        lambda driver: len(driver.find_elements(By.CSS_SELECTOR, RESULTS)) == 2
    )
    assert [
        el.text for el in signed_in.find_elements(By.CSS_SELECTOR, ".image-card-name")
    ] == [path.name for path in images]
    WebDriverWait(signed_in, 10).until(
        lambda driver: driver.execute_script(
            "return [...document.querySelectorAll('img[alt=after]')]"
            ".every(img => img.complete && img.naturalWidth === 40)"
        )
    )
    expect_text(signed_in, "#toast.success.show", "2 images processed")
    signed_in.execute_script("window.scrollTo({top: 0, behavior: 'instant'})")
    save_evidence(signed_in, "parallelvision-batch-results")
    signed_in.find_element(By.XPATH, "//div[@class='tab'][text()='Timing']").click()
    expect_text(signed_in, "#timing-body", "grayscale")
    assert len(signed_in.find_elements(By.CSS_SELECTOR, "#timing-body tr")) == 2
    signed_in.find_element(By.XPATH, "//div[@class='tab'][text()='Pool Activity']").click()
    expect_text(signed_in, "#pool-log", "All tasks completed")


def test_rotation_swaps_output_dimensions(signed_in, images):
    select_images(signed_in, images[0])
    find(signed_in, "[data-aug='rotate90'] .aug-name").click()
    launch(signed_in)
    expect_text(signed_in, ".image-meta", "24×40")
    WebDriverWait(signed_in, 12).until(
        lambda driver: driver.execute_script(
            "const image = document.querySelector('img[alt=after]');"
            "return image && image.naturalWidth === 24 && image.naturalHeight === 40;"
        )
    )


def test_processed_result_downloads_as_jpeg(signed_in, images):
    select_images(signed_in, images[0])
    select_filter(signed_in, "grayscale")
    launch(signed_in)
    click_in_view(signed_in, visible(signed_in, ".download-btn[data-dl]"))
    path = signed_in.downloads / "processed_orange.jpg"
    WebDriverWait(signed_in, 12).until(lambda _: path.is_file())
    assert path.read_bytes().startswith(b"\xff\xd8\xff")
