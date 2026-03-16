import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as apigwv2 from 'aws-cdk-lib/aws-apigatewayv2';
import * as integrations from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as path from 'path';

export class MedTrackStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const tableVitals = new dynamodb.Table(this, 'Vitals', {
      partitionKey: { name: 'patient_id', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'ts', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const tableLatest = new dynamodb.Table(this, 'LatestVitals', {
      partitionKey: { name: 'patient_id', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const tableAlerts = new dynamodb.Table(this, 'Alerts', {
      partitionKey: { name: 'id', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const tablePolicies = new dynamodb.Table(this, 'Policies', {
      partitionKey: { name: 'patient_id', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const lambdaEnv = {
      TABLE_VITALS: tableVitals.tableName,
      TABLE_LATEST: tableLatest.tableName,
      TABLE_ALERTS: tableAlerts.tableName,
      TABLE_POLICIES: tablePolicies.tableName,
    };

    const mkFn = (name: string, file: string) => new lambda.Function(this, name, {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: file + '.handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '..', '..', 'lambdas')),
      environment: lambdaEnv
    });

    const ingestFn = mkFn('IngestFn', 'ingest');
    const latestFn = mkFn('LatestFn', 'latest');
    const vitalsFn = mkFn('VitalsFn', 'vitals');
    const alertsFn = mkFn('AlertsFn', 'alerts');
    const ackFn = mkFn('AckFn', 'ack');
    const resolveFn = mkFn('ResolveFn', 'resolve');
    const policyFn = mkFn('PolicyFn', 'policy');

    tableVitals.grantReadWriteData(ingestFn);
    tableLatest.grantReadWriteData(ingestFn);
    tableAlerts.grantReadWriteData(ingestFn);
    tablePolicies.grantReadWriteData(policyFn);

    tableLatest.grantReadData(latestFn);
    tableVitals.grantReadData(vitalsFn);
    tableAlerts.grantReadData(alertsFn);
    tableAlerts.grantReadWriteData(ackFn);
    tableAlerts.grantReadWriteData(resolveFn);

    const httpApi = new apigwv2.HttpApi(this, 'Api');
    httpApi.addRoutes({ path: '/ingest', methods: [apigwv2.HttpMethod.POST], integration: new integrations.HttpLambdaIntegration('IngestInt', ingestFn)});
    httpApi.addRoutes({ path: '/latest/{patientId}', methods: [apigwv2.HttpMethod.GET], integration: new integrations.HttpLambdaIntegration('LatestInt', latestFn)});
    httpApi.addRoutes({ path: '/vitals/{patientId}', methods: [apigwv2.HttpMethod.GET], integration: new integrations.HttpLambdaIntegration('VitalsInt', vitalsFn)});
    httpApi.addRoutes({ path: '/alerts', methods: [apigwv2.HttpMethod.GET], integration: new integrations.HttpLambdaIntegration('AlertsInt', alertsFn)});
    httpApi.addRoutes({ path: '/alerts/{alertId}/ack', methods: [apigwv2.HttpMethod.POST], integration: new integrations.HttpLambdaIntegration('AckInt', ackFn)});
    httpApi.addRoutes({ path: '/alerts/{alertId}/resolve', methods: [apigwv2.HttpMethod.POST], integration: new integrations.HttpLambdaIntegration('ResolveInt', resolveFn)});
    httpApi.addRoutes({ path: '/policies/{patientId}', methods: [apigwv2.HttpMethod.POST], integration: new integrations.HttpLambdaIntegration('PolicyInt', policyFn)});

    new cdk.CfnOutput(this, 'ApiUrl', { value: httpApi.apiEndpoint });
  }
}
