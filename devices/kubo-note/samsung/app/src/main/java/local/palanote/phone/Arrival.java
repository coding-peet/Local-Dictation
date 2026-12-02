package local.palanote.phone;
import android.app.*;
import android.content.*;
import android.os.Build;
import android.location.LocationManager;
import java.util.*;
import org.json.*;

public final class Arrival extends BroadcastReceiver {
    private static PendingIntent target(Context c, Intent intent, int flags) {
        return PendingIntent.getBroadcast(c, 11, intent,
            flags | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0));
    }

    static void applyPairChange(Context c, Store.ArrivalChange change) throws JSONException {
        if (change == Store.ArrivalChange.KEEP) return;
        c.getSystemService(NotificationManager.class).cancel(12);
        PendingIntent old = target(c, new Intent(c, Arrival.class), PendingIntent.FLAG_NO_CREATE);
        if (old != null) {
            try { c.getSystemService(LocationManager.class).removeProximityAlert(old); }
            catch (SecurityException revokedLocationPermission) { /* Cancellation still invalidates delivery. */ }
            finally { old.cancel(); }
        }
        if (change == Store.ArrivalChange.RELOCATE) {
            try { register(c); }
            catch (SecurityException revokedLocationPermission) { /* The enable button remains available. */ }
        }
    }

    static boolean acceptsArrival(boolean enabled, String registered, String delivered) {
        return enabled && Objects.equals(registered, delivered);
    }

    static void register(Context c) throws JSONException, SecurityException {
        JSONObject cfg = Store.config(c);
        String registration = UUID.randomUUID().toString();
        Intent intent = new Intent(c, Arrival.class).putExtra("arrivalId", registration);
        PendingIntent alert = target(c, intent, PendingIntent.FLAG_UPDATE_CURRENT);
        c.getSystemService(LocationManager.class).addProximityAlert(cfg.getDouble("lat"), cfg.getDouble("lon"), 150f, -1, alert);
        Store.prefs(c).edit().putBoolean("arrival", true).putString("arrivalId", registration).apply();
    }

    public void onReceive(Context c, Intent intent) {
        if (Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) {
            if (Store.prefs(c).getBoolean("arrival", false)) {
                try { register(c); } catch (Exception ignored) {}
            }
            return;
        }
        SharedPreferences prefs = Store.prefs(c);
        if (!acceptsArrival(prefs.getBoolean("arrival", false), prefs.getString("arrivalId", null),
                intent.getStringExtra("arrivalId")) || !intent.getBooleanExtra(LocationManager.KEY_PROXIMITY_ENTERING, false)) return;
        String items = String.join(", ", Store.list(c).keySet());
        if (items.isEmpty()) return;
        NotificationManager manager = c.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("shop", "Príchod do predajne", NotificationManager.IMPORTANCE_DEFAULT));
        PendingIntent open = PendingIntent.getActivity(c, 12, new Intent(c, Shopping.class), PendingIntent.FLAG_IMMUTABLE);
        manager.notify(12, new Notification.Builder(c, "shop").setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Nákupný zoznam").setContentText(items).setStyle(new Notification.BigTextStyle().bigText(items))
            .setContentIntent(open).setAutoCancel(true).build());
    }
}
