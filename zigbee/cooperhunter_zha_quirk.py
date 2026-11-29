"""ZHA quirk for the CooperHunter c6-cooperhunter-zb (esp32-c6-cooperhunter-zb project).

Copy to /config/custom_zha_quirks/ in Home Assistant. Needs in configuration.yaml:

    zha:
      custom_quirks_path: /config/custom_zha_quirks

(directly under zha:, NOT under zigpy_config: that was why it never loaded).

Exposes the manufacturer-specific cluster (0xFC00) that carries the
Cooper-Hunter-specific extras not covered by the standard Thermostat/Fan
clusters: swing mode, display, health (ionizer), sleep preset, and timer.

zigbee_esphome sends and expects these attributes WITHOUT a manufacturer code,
but zigpy adds the device's manufacturer code to every frame for a cluster in
0xFC00-0xFFFF unless the attribute says is_manufacturer_specific=False. Without
that, the device rejects every read/write.

Attribute map (must match esp32-c6-cooperhunter-zb.yaml's zigbee: config):
    0x0000  SwingMode      ENUM8   0=Off 1=Vertical 2=Horizontal 3=Both
    0x0001  DisplayEnabled BOOL
    0x0002  HealthEnabled  BOOL    (ionizer)
    0x0003  SleepEnabled   BOOL    (sleep preset)
    0x0004  TimerMinutes   UINT16  0=disabled, 1-1440
    0x0005  TimerOnMode    BOOL    false=off-timer, true=on-timer
"""

from zigpy.quirks import CustomCluster
from zigpy.quirks.v2 import EntityType, QuirkBuilder
import zigpy.types as t
from zigpy.zcl.clusters.hvac import Thermostat
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef

MANUFACTURER = "CooperHunter"
MODEL = "c6-cooperhunter-zb"


class SwingMode(t.enum8):
    Off = 0x00
    Vertical = 0x01
    Horizontal = 0x02
    Both = 0x03


class ACMode(t.enum8):
    """Thermostat SystemMode values the AC firmware handles (see YAML on_value).

    ZHA's climate entity only offers off/heat_cool/cool/heat for this device,
    so Dry and Fan only are exposed through this select instead.
    """

    Off = 0x00
    Auto = 0x01
    Cool = 0x03
    Heat = 0x04
    Fan_only = 0x07
    Dry = 0x08


def _attr(attr_id: int, attr_type) -> ZCLAttributeDef:
    return ZCLAttributeDef(
        id=attr_id,
        type=attr_type,
        access="rw",
        is_manufacturer_specific=False,
    )


class CooperHunterExtraCluster(CustomCluster):
    """Custom cluster 0xFC00 exposed by the cooper_hunter_ac zigbee_esphome build."""

    cluster_id = 0xFC00
    name = "CooperHunterExtra"
    ep_attribute = "cooper_hunter_extra"

    class AttributeDefs(BaseAttributeDefs):
        swing_mode = _attr(0x0000, SwingMode)
        display = _attr(0x0001, t.Bool)
        health = _attr(0x0002, t.Bool)
        sleep = _attr(0x0003, t.Bool)
        timer_minutes = _attr(0x0004, t.uint16_t)
        timer_on_mode = _attr(0x0005, t.Bool)


(
    QuirkBuilder(MANUFACTURER, MODEL)
    .replaces(CooperHunterExtraCluster, endpoint_id=1)
    .switch(
        CooperHunterExtraCluster.AttributeDefs.display.name,
        CooperHunterExtraCluster.cluster_id,
        translation_key="display",
        fallback_name="Display",
    )
    .switch(
        CooperHunterExtraCluster.AttributeDefs.health.name,
        CooperHunterExtraCluster.cluster_id,
        translation_key="health",
        fallback_name="Health (ionizer)",
    )
    .switch(
        CooperHunterExtraCluster.AttributeDefs.sleep.name,
        CooperHunterExtraCluster.cluster_id,
        translation_key="sleep",
        fallback_name="Sleep preset",
    )
    .switch(
        CooperHunterExtraCluster.AttributeDefs.timer_on_mode.name,
        CooperHunterExtraCluster.cluster_id,
        translation_key="timer_on_mode",
        fallback_name="Timer on-mode",
    )
    .number(
        CooperHunterExtraCluster.AttributeDefs.timer_minutes.name,
        CooperHunterExtraCluster.cluster_id,
        min_value=0,
        max_value=1440,
        step=1,
        unit="min",
        translation_key="timer_minutes",
        fallback_name="Timer minutes",
    )
    .enum(
        CooperHunterExtraCluster.AttributeDefs.swing_mode.name,
        SwingMode,
        CooperHunterExtraCluster.cluster_id,
        translation_key="swing_mode",
        fallback_name="Swing mode",
    )
    .enum(
        Thermostat.AttributeDefs.system_mode.name,
        ACMode,
        Thermostat.cluster_id,
        entity_type=EntityType.STANDARD,
        translation_key="ac_mode",
        fallback_name="AC mode",
    )
    .add_to_registry()
)
