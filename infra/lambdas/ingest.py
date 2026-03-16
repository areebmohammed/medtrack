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
    body = json.loads(event.get('body') or '{}')
    # normalize ts
    ts = body.get('ts') or datetime.now(timezone.utc).isoformat()
    pid = body['patient_id']; did = body.get('device_id','d1')
    item = {
        'patient_id': pid,
        'ts': ts,
        'device_id': did,
        'hr': body.get('hr'),
        'spo2': body.get('spo2'),
        'steps': body.get('steps'),
        'motion': body.get('motion'),
    }
    # vitals (sort key ts as string ISO)
    T_VITALS.put_item(Item=item)
    # latest
    T_LATEST.put_item(Item={'patient_id': pid, 'ts': ts, 'hr': item['hr'], 'spo2': item['spo2'], 'steps': item['steps'], 'motion': item['motion']})
    # alerts
    pol = get_policy(pid)
    sev = severity_for(item, pol)
    if sev:
        aid = uuid.uuid4().hex
        T_ALERTS.put_item(Item={
            'id': aid, 'patient_id': pid, 'type':'threshold', 'severity': sev,
            'status':'open', 'opened_at': ts, 'context': {'reading': item, 'policy': pol}
        })
    return json_resp(200, {'ok': True})
