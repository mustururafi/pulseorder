pipeline {
  agent any

  options {
    disableConcurrentBuilds()
    timestamps()
  }

  environment {
    GHCR_HOST = 'ghcr.io'
    // Replace mustururafi with your GitHub username/org before running in Jenkins
    IMAGE_REPO = 'ghcr.io/mustururafi/pulseorder'
    MANIFEST_FILE = 'k8s/base/deployment-service-netpol.yaml'
  }

  stages {
    stage('Checkout & Resolve Commit SHA') {
      steps {
        checkout scm
        script {
          env.GIT_SHA_SHORT = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
          env.IMAGE_TAG = "${env.IMAGE_REPO}:sha-${env.GIT_SHA_SHORT}"
        }
        echo "Building immutable image tag: ${env.IMAGE_TAG}"
      }
    }

    stage('Build & Push to GHCR') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'ghcr-creds', usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')]) {
          sh """
            echo "\$GHCR_TOKEN" | docker login ${GHCR_HOST} -u "\$GHCR_USER" --password-stdin
            docker build -t "${env.IMAGE_TAG}" .
            docker push "${env.IMAGE_TAG}"
          """
        }
      }
    }

    stage('Update GitOps Manifest Tag') {
      steps {
        sh """
          sed -i "s|image: ghcr.io/.*/pulseorder:.*|image: ${env.IMAGE_TAG}|g" "${env.MANIFEST_FILE}"
          git diff "${env.MANIFEST_FILE}" || true
        """
      }
    }
  }

  post {
    cleanup {
      sh 'docker logout ghcr.io >/dev/null 2>&1 || true'
    }
  }
}
