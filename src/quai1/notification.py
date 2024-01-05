from asgiref.sync import async_to_sync


def notify(date_notify, channel_layer, user, message):
    """
    Automatically notify connected users
    """
    message = {'date': date_notify.strftime('%Y-%m-%d'), 'value': message}
    async_to_sync(channel_layer.group_send)(
        str(user),
        {'type': 'notify', 'message': message}
    )
