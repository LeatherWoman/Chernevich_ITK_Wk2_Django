class ExternalConfig:
    """Конфигурация внешних сервисов"""

    EVENTS_PROVIDER_URL = "https://events.k3scluster.tech/api/events/"
    EVENTS_PROVIDER_JWT = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc19zdGFmZiI6ZmFsc2UsInN1YiI6IjI3IiwiZXhwIjoxNzY0Njk1NDU5LCJpYXQiOjE3NjQ2MDkwNTl9.rnBrkhB1Y80KEZj0w7fS5YhWVsjAPzoZQVH6HZ-i_dwuMuIyHR_MGY2aEr5q4PxtTq-4CkCDV0mnLeL2X0Em-PqKQSsCOqbVtjX4nPDB5siNDwCaS6MyKRBYkARkagkpYfwNUwRVcEkypHXqo-H4S1WZQ7665ZMc98pCZztxFffjwZqODrMvNRtmxEBL6oVOjuDNYYMPpeM-qMX-767ASqDQcGpBWwDPvtXrrkL6K3DQ3Jre97q8VHwlh0GPahbJExFXFDlS0B6GmdagdYsnH7GWndMOQsVrQMBbJ_ZWYD6plIUZKiHi2npXoVlQsJT1T337kDtmDgVPvfxQZNFKlA"

    NOTIFICATION_SERVICE_URL = (
        "https://notifications.k3scluster.tech/api/notifications/"
    )
    NOTIFICATION_SERVICE_JWT = EVENTS_PROVIDER_JWT
    NOTIFICATION_SERVICE_OWNER_ID = "27"

    @classmethod
    def get_events_provider_headers(cls):
        return {
            "Authorization": f"Bearer {cls.EVENTS_PROVIDER_JWT}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    @classmethod
    def get_notification_service_headers(cls):
        return {
            "Authorization": f"Bearer {cls.NOTIFICATION_SERVICE_JWT}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
