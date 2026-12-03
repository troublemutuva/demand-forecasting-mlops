output "ecr_repository"  { value = aws_ecr_repository.api.name }
output "artifact_bucket" { value = aws_s3_bucket.artifacts.bucket }
output "github_role_arn" { value = aws_iam_role.github.arn }
output "instance_id"     { value = aws_instance.app.id }
output "api_url"         { value = "http://${aws_instance.app.public_ip}:8000/docs" }
output "grafana_url"     { value = "http://${aws_instance.app.public_ip}:3000" }
