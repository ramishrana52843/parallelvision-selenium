FROM python:3.12-slim

# Matched Chrome for Testing binaries for the amd64 Jenkins host.
ARG CHROME_VERSION=159.0.8154.59
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates curl unzip fonts-liberation libasound2t64 libatk-bridge2.0-0t64 \
      libatspi2.0-0t64 libcups2t64 libdrm2 libgbm1 libglib2.0-0t64 libgtk-3-0t64 \
      libnspr4 libnss3 libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 \
      libxfixes3 libxkbcommon0 libxrandr2 \
 && rm -rf /var/lib/apt/lists/* \
 && base="https://storage.googleapis.com/chrome-for-testing-public/${CHROME_VERSION}/linux64" \
 && curl -fsSL --retry 3 "$base/chrome-headless-shell-linux64.zip" -o /tmp/chrome.zip \
 && unzip -q /tmp/chrome.zip -d /opt \
 && rm /tmp/chrome.zip \
 && curl -fsSL --retry 3 "$base/chromedriver-linux64.zip" -o /tmp/driver.zip \
 && unzip -q /tmp/driver.zip -d /opt \
 && rm /tmp/driver.zip \
 && /opt/chrome-headless-shell-linux64/chrome-headless-shell --version \
 && /opt/chromedriver-linux64/chromedriver --version

ENV CHROME_BIN=/opt/chrome-headless-shell-linux64/chrome-headless-shell \
    CHROMEDRIVER=/opt/chromedriver-linux64/chromedriver \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp

WORKDIR /suite
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY conftest.py test_parallelvision.py ./
ENTRYPOINT ["python", "-m", "pytest", "-p", "no:cacheprovider"]
CMD ["-v", "--junitxml=/reports/selenium.xml"]
