output "ecr_repository_urls" {
  description = "ECR URLs for CanchaYa service images."
  value       = { for name, repo in aws_ecr_repository.app : name => repo.repository_url }
}

output "ecr_registry" {
  description = "ECR registry hostname for this AWS account and region."
  value       = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
}

output "eks_cluster_name" {
  description = "EKS cluster name."
  value       = module.eks.cluster_name
}

output "vpc_id" {
  description = "CanchaYa VPC ID."
  value       = module.vpc.vpc_id
}

output "rds_endpoint" {
  description = "Private PostgreSQL endpoint hostname."
  value       = aws_db_instance.postgres.address
}

output "database_secret_arn" {
  description = "Secrets Manager ARN containing PostgreSQL credentials."
  value       = aws_secretsmanager_secret.database.arn
}

output "secrets_reader_role_arn" {
  description = "IRSA role ARN for the Kubernetes Secrets Store CSI provider."
  value       = aws_iam_role.secrets_reader.arn
}

output "alb_controller_role_arn" {
  description = "IRSA role ARN for AWS Load Balancer Controller."
  value       = aws_iam_role.alb_controller.arn
}

output "github_actions_role_arn" {
  description = "Set this as the GitHub Actions AWS_ROLE_ARN repository variable."
  value       = aws_iam_role.github_actions.arn
}

output "frontend_bucket_name" {
  description = "Private S3 bucket serving the static frontend through CloudFront."
  value       = aws_s3_bucket.frontend.id
}

output "cloudfront_domain_name" {
  description = "CloudFront frontend URL."
  value       = aws_cloudfront_distribution.frontend.domain_name
}
