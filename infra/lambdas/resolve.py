import os, json, boto3, uuid
from datetime import datetime, timedelta, timezone
dynamodb = boto3.resource('dynamodb')
T_VITALS = dynamodb.Table(os.environ['TABLE_VITALS'])
T_LATEST = dynamodb.Table(os.environ['TABLE_LATEST'])
T_ALERTS = dynamodb.Table(os.environ['TABLE_ALERTS'])
T_POLICIES = dynamodb.Table(os.environ['TABLE_POLICIES'])

def json_resp(status, body):
    return {'statusCode': status, 'headers': {'content-type': 'application/json'}, 'body': json.dumps(body, default=str)}

def get_policy(patient_id):
    r = T_POLICIES.get_item(Key={'patient_id': patient_id})
    if 'Item' in r: return r['Item']
    # default
    item = {'patient_id': patient_id, 'hr_min': 40, 'hr_max': 140, 'spo2_min': 92}
    T_POLICIES.put_item(Item=item)
    return item

def severity_for(reading, policy):
    sev = None
    hr = reading.get('hr'); spo2 = reading.get('spo2')
    if hr is not None:
        if hr < policy['hr_min'] - 10 or hr > policy['hr_max'] + 10: sev = 'critical'
        elif hr < policy['hr_min'] or hr > policy['hr_max']: sev = 'high'
    if spo2 is not None:
        if spo2 < policy['spo2_min'] - 4: sev = 'critical'
        elif spo2 < policy['spo2_min']: sev = 'high' if sev is None else sev
    return sev

def handler(event, ctx):
    aid = event['pathParameters']['alertId']
    r = T_ALERTS.get_item(Key={'id': aid})
    if 'Item' not in r: return json_resp(404, {'error':'not found'})
    it = r['Item']; it['status']='resolved'; it['resolved_at']=datetime.now(timezone.utc).isoformat()
    T_ALERTS.put_item(Item=it)
    return json_resp(200, {'ok': True})
