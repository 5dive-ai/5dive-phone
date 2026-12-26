package stub;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.widget.*;

/** A stand-in for a chat app or for the 5dive app: a few buttons, each press written to the log. */
public class Stub extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        String me = getPackageName(), what = String.valueOf(getIntent().getAction());
        if (what.equals("stub.NOTE")) { note(me.equals("ai.fivedive.app") ? "5dive" : "WhatsApp"); finish(); return; }
        if (me.equals("ai.fivedive.app") && !what.equals("stub.PLAIN")) {     // as the real one: our page, in the browser, in this app's own task
            Bundle x = new Bundle(); x.putBinder("android.support.customtabs.extra.SESSION", null);
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://my.5dive.ai/")).setPackage("com.android.chrome").putExtras(x));
            return;
        }
        LinearLayout l = new LinearLayout(this); l.setOrientation(LinearLayout.VERTICAL); l.setPadding(40, 500, 40, 40);
        for (String t : new String[] {"✅ Approve", "Send"}) {
            Button k = new Button(this); k.setText(t); k.setAllCaps(false);
            k.setOnClickListener(v -> Log.i("stub", me + " pressed " + t));
            l.addView(k, new LinearLayout.LayoutParams(-1, 260));
        }
        setContentView(l);
    }
    private void note(String name) {
        NotificationManager m = getSystemService(NotificationManager.class);
        m.createNotificationChannel(new NotificationChannel("c", "c", NotificationManager.IMPORTANCE_DEFAULT));
        PendingIntent p = PendingIntent.getActivity(this, 1, new Intent("stub.PRESSED").setClass(this, Pressed.class), PendingIntent.FLAG_IMMUTABLE);
        m.notify(1, new Notification.Builder(this, "c").setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("A question").setContentText("Pay 40 dollars?")
                .addAction(new Notification.Action.Builder(null, "Open " + name, p).build()).build());
    }
    public static class Pressed extends Activity {
        @Override protected void onCreate(Bundle b) { super.onCreate(b); Log.i("stub", getPackageName() + " pressed the notification"); finish(); }
    }
}
