package ai.fivedive.phone;

import java.io.*;
import java.util.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.*;

/** Rule.java over the same questions as lib/owner.py: one a line on stdin, the answer on stdout. */
public final class OwnerCheck {
    static Rule.Node node(Element e) {
        Rule.Node n = new Rule.Node();
        n.pkg = e.getAttribute("package"); n.cls = e.getAttribute("class"); n.text = e.getAttribute("text"); n.desc = e.getAttribute("content-desc");
        n.link = e.getAttribute("link");
        String id = e.getAttribute("resource-id"); n.id = id.substring(id.lastIndexOf('/') + 1);
        n.click = e.getAttribute("clickable").equals("true"); n.focus = e.getAttribute("focused").equals("true"); n.edit = n.cls.contains("EditText");
        String[] b = e.getAttribute("bounds").replaceAll("^\\[|\\]$", "").split("\\]\\[|,");
        n.l = Integer.parseInt(b[0]); n.t = Integer.parseInt(b[1]); n.r = Integer.parseInt(b[2]); n.b = Integer.parseInt(b[3]);
        n.kids.addAll(kids(e));
        return n;
    }
    static List<Rule.Node> kids(Element e) {
        List<Rule.Node> o = new ArrayList<>();
        for (Node c = e.getFirstChild(); c != null; c = c.getNextSibling()) if (c instanceof Element) o.add(node((Element) c));
        return o;
    }
    public static void main(String[] a) throws Exception {
        Rule rule; try (InputStream in = new FileInputStream(a[0])) { rule = new Rule(in); }
        PrintStream out = new PrintStream(System.out, true, "UTF-8");
        BufferedReader r = new BufferedReader(new InputStreamReader(System.in, "UTF-8"));
        for (String s; (s = r.readLine()) != null; ) {
            String[] q = s.split("\t", -1);
            if (q[0].equals("open")) { out.println(rule.open(q[1])); continue; }
            List<Rule.Node> on = kids(DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(new File(q[1])).getDocumentElement());
            if (q[0].equals("screen")) out.println(rule.screen(on, q[2]));
            else if (q[0].equals("enter")) out.println(rule.enter(on));
            else if (q.length == 4) out.println(rule.tap(on, Integer.parseInt(q[2]), Integer.parseInt(q[3])));
            else out.println(rule.swipe(on, Integer.parseInt(q[2]), Integer.parseInt(q[3]), Integer.parseInt(q[4]), Integer.parseInt(q[5])));
        }
    }
}
