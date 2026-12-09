from drf_spectacular.utils import extend_schema_field
from rest_framework.serializers import (
    HyperlinkedIdentityField,
    BooleanField,
    CharField,
    ValidationError,
    SerializerMethodField,
    JSONField,
)
from netbox.api.serializers import PrimaryModelSerializer
from ipam.api.serializers import IPAddressSerializer

from ipam.models import IPAddress
from netbox_load_balancing.api.serializers import VirtualIPPoolSerializer
from netbox_load_balancing.models import VirtualIP
from netbox_load_balancing.utils import _find_free_ip


class VirtualIPSerializer(PrimaryModelSerializer):
    url = HyperlinkedIdentityField(
        view_name="plugins-api:netbox_load_balancing-api:virtualip-detail"
    )
    dns_name = CharField(required=False)
    virtual_pool = VirtualIPPoolSerializer(nested=True, required=True, allow_null=False)
    address = IPAddressSerializer(nested=True, required=False, allow_null=True)
    disabled = BooleanField(required=False, default=False)
    route_health_injection = BooleanField(required=False, default=False)
    config_context = SerializerMethodField(read_only=True)

    class Meta:
        model = VirtualIP
        fields = (
            "id",
            "url",
            "display",
            "name",
            "dns_name",
            "virtual_pool",
            "address",
            "disabled",
            "route_health_injection",
            "description",
            "comments",
            "tags",
            "custom_fields",
            "local_context_data",
            "config_context",
            "created",
            "last_updated",
        )
        brief_fields = (
            "id",
            "url",
            "description",
            "display",
            "disabled",
            "name",
            "dns_name",
            "route_health_injection",
        )

    @extend_schema_field(JSONField(allow_null=True))
    def get_config_context(self, obj):
        return obj.get_config_context()

    def validate(self, data):
        error_message = {}
        if isinstance(data, dict):
            virtual_pool = data.get("virtual_pool") or getattr(
                self.instance, "virtual_pool", None
            )
            if virtual_pool is not None:
                q = virtual_pool.virtualippoolassignment_related.filter(
                    disabled=False
                )
                if not q.exists():
                    error_message_virtual_pool = "No Prefixes or IP Ranges have been assigned to this Virtual Pool"
                    error_message["virtual_pool"] = [error_message_virtual_pool]
                    raise ValidationError(error_message)

                if (address := data.get("address")) is not None:
                    if not any(
                        item.assigned_object.get_child_ips()
                        .filter(pk=address.pk)
                        .exists()
                        for item in q
                    ):
                        error_message_address = "Address is not in Prefix or Range associated to this Virtual Pool"
                        error_message["address"] = [error_message_address]
                elif self.instance is None or self.instance.address_id is None:
                    ip, obj = _find_free_ip(virtual_pool)
                    if ip is None:
                        error_message_address = (
                            "No free IP addresses assigned to this Virtual Pool"
                        )
                        error_message["address"] = [error_message_address]
                    else:
                        data["address"] = IPAddress.objects.create(
                            address=ip,
                            status="active",
                            dns_name=data.get("dns_name") or "",
                            vrf=obj.vrf,
                            tenant=obj.tenant,
                        )
        if error_message:
            raise ValidationError(error_message)
        return super().validate(data)
