// Linux/macOS agent: Python 3.10, Java 17, Allure CLI and browser OS libraries.
pipeline {
    agent any
    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }
    parameters {
        choice(name: 'MODE', choices: ['local', 'unit', 'real'], description: '默认本地模拟')
        choice(name: 'TARGET_ENV', choices: ['test', 'dev', 'staging', 'prod'], description: '配置环境')
        choice(name: 'BROWSER', choices: ['chromium', 'firefox', 'webkit'], description: '浏览器')
        booleanParam(name: 'NOTIFY', defaultValue: false, description: '启用真实 Webhook 投递')
    }
    environment {
        UI_RUNS_DIR = "reports/jenkins/${BUILD_NUMBER}"
    }
    triggers {
        cron('TZ=Asia/Shanghai\n0 2 * * *')
    }
    stages {
        stage('Checkout') {
            steps { checkout scm }
        }
        stage('Dependencies') {
            steps {
                sh '''
                    python3.10 -m venv .venv
                    .venv/bin/python -m pip install -r requirements.txt
                    .venv/bin/python -m playwright install "$BROWSER"
                '''
            }
        }
        stage('Tests, report and notification') {
            steps {
                script {
                    def execute = {
                        sh '''
                            set -- --mode "$MODE" --env "$TARGET_ENV" --browser "$BROWSER" \
                                --runs-dir "$UI_RUNS_DIR"
                            if [ "$NOTIFY" = true ]; then
                                set -- "$@" --notify
                            else
                                set -- "$@" --no-notify
                            fi
                            .venv/bin/python scripts/run_tests.py "$@"
                        '''
                    }
                    def notifyOrRun = {
                        if (params.NOTIFY) {
                            withCredentials([string(credentialsId: 'ui-feishu-webhook', variable: 'UI_TEST_WEBHOOK_URL')]) {
                                execute()
                            }
                        } else {
                            execute()
                        }
                    }
                    if (params.MODE == 'real') {
                        withCredentials([
                            usernamePassword(credentialsId: 'ui-admin', usernameVariable: 'ACCOUNT_PREFIX_ADMIN_USERNAME', passwordVariable: 'ACCOUNT_PREFIX_ADMIN_PASSWORD'),
                            usernamePassword(credentialsId: 'ui-tester', usernameVariable: 'ACCOUNT_PREFIX_TESTER_USERNAME', passwordVariable: 'ACCOUNT_PREFIX_TESTER_PASSWORD')
                        ]) {
                            notifyOrRun()
                        }
                    } else {
                        notifyOrRun()
                    }
                }
            }
        }
    }
    post {
        always {
            junit allowEmptyResults: true, testResults: "${env.UI_RUNS_DIR}/**/junit.xml"
            archiveArtifacts allowEmptyArchive: true, artifacts: "${env.UI_RUNS_DIR}/**"
        }
    }
}
