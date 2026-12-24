output "url" {
  value = one([for site in aws_cloudfront_distribution.site : "https://${site.domain_name}"])
}

output "site_bucket" {
  value = one(aws_s3_bucket.site[*].id)
}

output "distribution_id" {
  value = one(aws_cloudfront_distribution.site[*].id)
}

output "user_pool" {
  description = "Where an admin adds people and puts them in a team."
  value       = one(aws_cognito_user_pool.people[*].id)
}

output "function_url" {
  description = "For the check that a direct call is refused, and for infra/track_record."
  value       = aws_lambda_function_url.api.function_url
}

output "origin_secret" {
  description = "The header value that proves a call came through CloudFront."
  value       = random_password.origin.result
  sensitive   = true
}
