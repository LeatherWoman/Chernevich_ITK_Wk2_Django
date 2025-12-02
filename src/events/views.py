from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Event
from .serializers import EventRegistrationSerializer, EventSerializer


class EventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EventSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    search_fields = ["name"]
    ordering_fields = ["event_time"]
    ordering = ["event_time"]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Event.objects.select_related("venue").filter(
            status=Event.EventStatus.OPEN
        )
        return queryset

    @action(detail=True, methods=["post"], url_path="register")
    def register(self, request, pk=None):
        """Регистрация на мероприятие"""
        event = self.get_object()

        serializer = EventRegistrationSerializer(
            data={**request.data, "event": event.id}
        )

        if serializer.is_valid():
            registration = serializer.save()

            return Response(
                {
                    "message": "Registration successful",
                    "confirmation_code": registration.confirmation_code,
                    "registration_id": registration.id,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
