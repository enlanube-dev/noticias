export type ClaveTema =
  | "ai-ml"
  | "databases"
  | "storage"
  | "networking"
  | "security"
  | "serverless"
  | "compute"
  | "devops";

export type Estado = "ga" | "preview";

export interface Tema {
  clave: ClaveTema;
  nombre: string;
  corto: string;
  color: string;
  patron: RegExp;
}

export interface DatosClasificables {
  title_en: string;
  services: string[];
}

export const TEMAS: readonly Tema[] = [
  {
    clave: "ai-ml",
    nombre: "Inteligencia artificial",
    corto: "AI / ML",
    color: "#A855F7",
    patron:
      /\b(Bedrock|SageMaker|Amazon Q|Kiro|Claude|GPT|OpenAI|Comprehend|Rekognition|Textract|Transcribe|Polly|Personalize|Kendra|AI|machine learning|generative|foundation models?|AWS Quick|AWS Transform)\b/i,
  },
  {
    clave: "databases",
    nombre: "Bases de datos",
    corto: "Databases",
    color: "#22C55E",
    patron:
      /\b(RDS|Aurora|DynamoDB|ElastiCache|Neptune|DocumentDB|MemoryDB|Keyspaces|Timestream|Redshift|DSQL|Valkey|PostgreSQL|MySQL|MariaDB|SQL Server|Oracle|databases?)\b/i,
  },
  {
    clave: "storage",
    nombre: "Storage",
    corto: "Storage",
    color: "#14B8A6",
    patron: /\b(S3|EBS|EFS|FSx|Glacier|AWS Backup|Storage Gateway|DataSync)\b/i,
  },
  {
    clave: "networking",
    nombre: "Networking",
    corto: "Networking",
    color: "#3B82F6",
    patron:
      /\b(VPC|Direct Connect|Route 53|CloudFront|Load Balancers?|NLBs?|ALBs?|PrivateLink|Transit Gateway|Global Accelerator|Cloud WAN|VPN|QUIC|BGP)\b/i,
  },
  {
    clave: "security",
    nombre: "Seguridad",
    corto: "Security",
    color: "#EF4444",
    patron:
      /\b(IAM|Identity and Access Management|STS|Security Token Service|Secrets Manager|KMS|GuardDuty|Security Hub|WAF|Shield|Macie|Inspector|Cognito|Access Analyzer|Sign-In|Certificate Manager|CloudTrail|Organizations|Credentials? Provider|OIDC|encryption)\b/i,
  },
  {
    clave: "serverless",
    nombre: "Serverless",
    corto: "Serverless",
    color: "#EAB308",
    patron:
      /\b(Lambda|Step Functions|EventBridge|API Gateway|SQS|SNS|Fargate|App Runner|Amplify|serverless)\b/i,
  },
  {
    clave: "compute",
    nombre: "Compute",
    corto: "Compute",
    color: "#F97316",
    patron:
      /\b(EC2|Outposts?|Local Zones|ECS|EKS|Lightsail|AWS Batch|Graviton|Elastic Beanstalk|Wavelength)\b/i,
  },
  {
    clave: "devops",
    nombre: "DevOps",
    corto: "DevOps",
    color: "#818CF8",
    patron:
      /\b(CloudFormation|CDK|CLI|SDKs?|CodeBuild|CodePipeline|CodeDeploy|CodeCatalyst|CloudWatch|Systems Manager|X-Ray|Terraform|observability)\b/i,
  },
];

const POR_CLAVE = new Map(TEMAS.map((tema) => [tema.clave, tema]));
const PREVIEW = /\bpreviews?\b/i;
const GA = /\b(generally available|general availability)\b/i;

export function temaPorClave(clave: string): Tema | undefined {
  return POR_CLAVE.get(clave as ClaveTema);
}

export function clasificar(datos: DatosClasificables): Tema | undefined {
  const porTitulo = TEMAS.find((tema) => tema.patron.test(datos.title_en));
  if (porTitulo) {
    return porTitulo;
  }
  return TEMAS.find((tema) => datos.services.some((servicio) => tema.patron.test(servicio)));
}

export function estado(datos: DatosClasificables): Estado | undefined {
  if (PREVIEW.test(datos.title_en)) {
    return "preview";
  }
  if (GA.test(datos.title_en)) {
    return "ga";
  }
  return undefined;
}
