BASE='https://rest.api.eu-central-1.production.jet-external.com'

read -r -d '' PATHS <<'EOF'
/ /v1/ /v2/ /api/ /api/v1/ /api/v2/ /rest/ /rest/v1/ /services/
/health /healthz /live /ready /status /version /info /_ping /_status
/robots.txt /sitemap.xml

# OpenAPI/Swagger
/openapi /openapi.json /openapi.yaml /openapi/v1.json /openapi/v2.json
/v1/openapi.json /v2/openapi.json /api/openapi.json /api/v1/openapi.json
/swagger /swagger.json /swagger.yaml /v1/swagger.json /v2/swagger.json
/api/swagger.json /api/swagger.yaml
/swagger-ui /swagger-ui/ /swagger-ui.html /swagger-ui/index.html
/swagger-resources /swagger-resources/configuration/ui /swagger-resources/configuration/security
/v3/api-docs /v3/api-docs/swagger-config /api-docs /api/docs /api-docs.json
/schema /schema.json /schema.yaml /api/schema /api/schema.json

# ReDoc / RapiDoc / explorers
/redoc /redoc/ /docs /docs/ /documentation /api/documentation
/rapidoc /api-explorer /explorer

# Framework-specific
# FastAPI
/docs#/ /redoc#/ /openapi.json
# Spring (Actuator + springdoc)
/actuator /actuator/health /actuator/health/readiness /actuator/info
/actuator/openapi /actuator/swaggerui /actuator/swagger-ui /v3/api-docs
# NestJS
/api /api-json /api-yaml
# Django REST Framework
/schema/swagger-ui/ /schema/redoc/
/swagger/index.html /swagger-ui/index.html

# GraphQL (if applicable)
/graphql /graphiql /playground /altair

# Postman exports
/postman.json /postman_collection.json /postman

# OData / SOAP (occasionally present)
/$metadata /wsdl ?wsdl
EOF

# Run gently (adds Accept header, shows HTTP code)
printf '%s\n' $PATHS | sed 's#//#/#g' | awk 'NF' | while read -r p; do
  curl -sS -o /dev/null -w '{"code":%{http_code},"url":"%{url_effective}"}\n' "$BASE$p"
  sleep 0.15
done
