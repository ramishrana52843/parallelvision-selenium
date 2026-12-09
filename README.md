# ParallelVision Selenium tests

This suite uses pytest, Selenium, headless Google Chrome for Testing, and the
matching ChromeDriver. It contains 21 browser cases covering registration,
sessions, gallery navigation, MySQL availability, upload validation, the worker
pool, batch processing, image rotation, timing, and downloads.

Jenkins checks out this repository in the ParallelVision application build.
Its test container joins the Compose network and reaches Flask using the web
service name, http://web:8000. Pytest writes a JUnit report and Chrome screenshots
to the mounted reports directory.

To reproduce the test stage on the Docker host after the application stack is
healthy, run:

```sh
docker build -t parallelvision-selenium:assignment3 .
mkdir -p reports
docker run --rm --network parallelvision-a3_default \
  --user "$(id -u):$(id -g)" --shm-size=128m \
  -e BASE_URL=http://web:8000 \
  -v "$PWD/reports:/reports" parallelvision-selenium:assignment3
```

The suite creates unique accounts under the reserved domain `example.test`.
The application instance used for CI must have registration email verification
disabled. The suite switches off optional S3 saves for its image jobs.
