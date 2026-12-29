{% set linked = integration_entities('simplisafe') %}
{% set classes = ['door', 'window', 'opening', 'motion', 'smoke', 'gas', 'carbon_monoxide', 'safety', 'moisture', 'vibration'] %}
{% set ns = namespace(sensors=[]) %}
{% for s in states.binary_sensor if s.attributes.get('device_class') in classes or s.entity_id in linked %}
{% set ns.sensors = ns.sensors + [s] %}
{% endfor %}
**Alarm and entry**
{% for s in (states.alarm_control_panel | list + states.lock | list) %}
- {{ s.name }} · {{ state_translated(s.entity_id) }}
{% endfor %}
{% if not linked %}
[Connect SimpliSafe](/config/integrations/dashboard/add?domain=simplisafe)
{% endif %}
{% if ns.sensors %}
{% for s in ns.sensors | sort(attribute='name') %}
- {{ s.name }} · {{ state_translated(s.entity_id) }}
{% endfor %}
{% elif (states.alarm_control_panel | list | count == 0) and (states.lock | list | count == 0) %}
No security devices reporting. Phone presence cannot confirm the house is secure.
{% endif %}
