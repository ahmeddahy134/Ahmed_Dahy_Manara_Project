import json
import boto3
import uuid
from datetime import datetime
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('SecureNotes')


def lambda_handler(event, context):
    """
    Secure Notes API - Lambda Handler
    Handles: POST /notes (create note) and GET /notes (list notes)
    Auth: Cognito JWT (validated by API Gateway authorizer)
    """

    http_method = event.get('httpMethod', '')
    path = event.get('path', '')

    # Extract the authenticated user's ID from Cognito claims
    # API Gateway injects this after JWT validation
    try:
        user_id = event['requestContext']['authorizer']['claims']['sub']
    except (KeyError, TypeError):
        return response(401, {'error': 'Unauthorized: missing user identity'})

    # Route requests
    if http_method == 'POST' and path == '/notes':
        return create_note(event, user_id)
    elif http_method == 'GET' and path == '/notes':
        return list_notes(user_id)
    else:
        return response(404, {'error': f'Route not found: {http_method} {path}'})


def create_note(event, user_id):
    """Create a new note for the authenticated user."""
    try:
        body = json.loads(event.get('body', '{}'))
    except json.JSONDecodeError:
        return response(400, {'error': 'Invalid JSON body'})

    title = body.get('title', '').strip()
    content = body.get('content', '').strip()

    if not title or not content:
        return response(400, {'error': 'Both title and content are required'})

    if len(title) > 200:
        return response(400, {'error': 'Title must be 200 characters or less'})

    if len(content) > 10000:
        return response(400, {'error': 'Content must be 10,000 characters or less'})

    note_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat() + 'Z'

    item = {
        'userId': user_id,          # Partition key — users only see their own notes
        'noteId': note_id,          # Sort key — unique per user
        'title': title,
        'content': content,
        'createdAt': timestamp,
    }

    table.put_item(Item=item)

    return response(201, {
        'message': 'Note created successfully',
        'noteId': note_id,
        'createdAt': timestamp,
    })


def list_notes(user_id):
    """List all notes for the authenticated user."""
    result = table.query(
        KeyConditionExpression=Key('userId').eq(user_id),
        # Return newest notes first using a scan index forward=False
        # (requires a GSI or sort key on createdAt for production use)
        ScanIndexForward=False,
    )

    notes = result.get('Items', [])

    # Strip content for the list view — client fetches full note if needed
    summary = [
        {
            'noteId': n['noteId'],
            'title': n['title'],
            'createdAt': n['createdAt'],
            'preview': n['content'][:120] + '…' if len(n['content']) > 120 else n['content'],
        }
        for n in notes
    ]

    return response(200, {
        'count': len(summary),
        'notes': summary,
    })


def response(status_code, body):
    """Helper to build a properly formatted API Gateway response."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            # Allow requests from any origin (tighten in production)
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
            'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
        },
        'body': json.dumps(body),
    }
