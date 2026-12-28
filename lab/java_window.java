// A practice window made with Java's Swing. Windows is told nothing about what is in it. Writes what was done in it to the file it is given.
//     java -Djavax.accessibility.assistive_technologies=com.sun.java.accessibility.AccessBridge lab/java_window.java state.json [rows of the table] [ask: with a question open from the start, or big: 2,000 menu entries, 1,500 buttons and a long text]
import java.awt.*;
import java.nio.file.*;
import java.util.*;
import javax.swing.*;
import javax.swing.table.*;
import javax.swing.tree.*;

public class java_window {
    static final Map<String, Object> S = new LinkedHashMap<>();
    static Path file;
    static JLabel show = new JLabel("Ready");
    static JFrame top;
    static DefaultTableModel people;
    static JTextField first;
    static JTextArea long_;

    static String text(Object x) {
        if (x == null || x instanceof Number || x instanceof Boolean) return "" + x;
        StringBuilder b = new StringBuilder("\"");
        for (char ch : x.toString().toCharArray()) b.append(ch == '"' || ch == '\\' ? "\\" + ch : ch < 32 || ch > 126 ? String.format("\\u%04x", (int) ch) : "" + ch);
        return b.append('"').toString();
    }
    static void put(String key, Object value) {
        S.put(key, value);
        StringBuilder b = new StringBuilder("{");
        for (var e : S.entrySet()) b.append(b.length() > 1 ? "," : "").append(text(e.getKey())).append(":").append(text(e.getValue()));
        try {
            Path next = Path.of(file + ".new");
            Files.writeString(next, b.append("}").toString());
            // The reader can poll during the handoff. REPLACE_EXISTING
            // alone removes the previous name before publishing the new one.
            for (int attempt = 0; ; attempt++) {
                try {
                    Files.move(next, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
                    break;
                } catch (AccessDeniedException busy) {
                    if (attempt == 4) throw busy;
                    Thread.sleep(10);
                }
            }
        } catch (Exception e) { System.err.println(e); }
        show.setText(key + " " + value);
    }
    static void more(String key) { put(key, (Integer) S.getOrDefault(key, 0) + 1); }
    static JButton button(String name, Runnable does) { JButton b = new JButton(name); b.addActionListener(e -> does.run()); return b; }
    static JMenuItem item(JMenu menu, String name, String keys, Runnable does) {
        JMenuItem i = new JMenuItem(name);
        if (keys != null) i.setAccelerator(KeyStroke.getKeyStroke(keys));
        i.addActionListener(e -> does.run()); menu.add(i); return i;
    }
    static JPanel row(Object... things) {
        JPanel p = new JPanel(new FlowLayout(FlowLayout.LEFT));
        for (Object x : things) p.add(x instanceof String s ? new JLabel(s) : (Component) x);
        return p;
    }

    public static void main(String[] a) {
        file = Path.of(a[0]);
        int many = a.length > 1 ? Integer.parseInt(a[1]) : 5;
        SwingUtilities.invokeLater(() -> { build(many); if (a.length > 2 && a[2].equals("ask")) ask(); if (a.length > 2 && a[2].equals("big")) big(); });
    }

    static void ask() { put("answer", JOptionPane.showConfirmDialog(top, "Really move the order to May?", "Move order", JOptionPane.YES_NO_OPTION) == 0 ? "yes" : "no"); }

    static void big() {
        JMenuBar bar = top.getJMenuBar(); JPanel all = new JPanel(new GridLayout(0, 2));
        for (int i = 0; i < 40; i++) { JMenu m = new JMenu("M" + i); bar.add(m); for (int j = 0; j < 50; j++) { String n = i + " " + j; item(m, "Entry " + n, null, () -> put("entry", n)); } }
        all.add(button("Open file", () -> { FileDialog d = new FileDialog(top, "Which one"); d.setVisible(true); put("file", "" + d.getFile()); }));
        for (int i = 0; i < 1500; i++) all.add(new JButton("Part " + i));
        JScrollPane side = new JScrollPane(all); side.setPreferredSize(new Dimension(260, 300)); top.add(side, BorderLayout.EAST);
        first.setText("a\uD83D\uDE00bc"); long_.setText("0123456789".repeat(500)); long_.setCaretPosition(10); long_.moveCaretPosition(900); top.pack(); put("big", true);
    }

    static void build(int many) {
        top = new JFrame(System.getProperty("practice.title", "Java Practice"));
        JMenuBar bar = new JMenuBar(); JMenu f = new JMenu("File"), out = new JMenu("Export"), edit = new JMenu("Edit");
        item(f, "New order", "ctrl N", () -> more("new")); item(f, "Save all", "ctrl S", () -> more("saves"));
        item(out, "As a table...", null, () -> put("export", "table")); item(out, "As text", null, () -> put("export", "text")); f.add(out);
        item(f, "Delete everything", "ctrl D", () -> more("wiped")); item(f, "Print", "ctrl P", () -> more("prints")).setEnabled(false);
        item(edit, "Undo", "ctrl Z", () -> more("undone"));
        bar.add(f); bar.add(edit); top.setJMenuBar(bar);

        JTextField name = new JTextField(18), city = new JTextField(12); JPasswordField code = new JPasswordField("s3cret", 8); JTextArea note = new JTextArea(3, 30); first = name; long_ = note;
        JLabel says = new JLabel("Name"); says.setLabelFor(name);
        name.addActionListener(e -> put("entered", name.getText()));
        JCheckBox loud = new JCheckBox("Loud"); loud.addActionListener(e -> put("loud", loud.isSelected()));
        JRadioButton small = new JRadioButton("Small"), large = new JRadioButton("Large"); ButtonGroup g = new ButtonGroup(); g.add(small); g.add(large);
        small.addActionListener(e -> put("size", "small")); large.addActionListener(e -> put("size", "large"));
        JComboBox<String> way = new JComboBox<>(new String[] {"Pickup", "Courier", "Post"}); way.addActionListener(e -> put("way", way.getSelectedItem()));
        JSlider level = new JSlider(0, 100, 30); level.addChangeListener(e -> put("level", level.getValue()));
        JSpinner count = new JSpinner(new SpinnerNumberModel(1, 0, 50, 1)); count.addChangeListener(e -> put("count", count.getValue()));
        JButton off = new JButton("Not now"); off.setEnabled(false);

        people = new DefaultTableModel(new Object[] {"Name", "Age", "City"}, 0) { public boolean isCellEditable(int r, int c) { return c == 2; } };
        String[] who = {"Ada", "Bob", "Cleo", "Dan", "Eve"};
        for (int i = 0; i < many; i++) people.addRow(new Object[] {i < 5 ? who[i] : "Person " + i, 30 + i % 50, i % 2 == 0 ? "Basel" : "Genf"});
        JTable table = new JTable(people);
        table.getSelectionModel().addListSelectionListener(e -> { if (!e.getValueIsAdjusting()) put("person", table.getSelectedRow() < 0 ? "" : table.getValueAt(table.getSelectedRow(), 0)); });
        String[] fruit = new String[40]; for (int i = 0; i < 40; i++) fruit[i] = "Fruit " + (i + 1);
        JList<String> list = new JList<>(fruit); list.setVisibleRowCount(5); list.addListSelectionListener(e -> { if (!e.getValueIsAdjusting()) put("fruit", list.getSelectedValue()); });
        DefaultMutableTreeNode root = new DefaultMutableTreeNode("Orders"), year = new DefaultMutableTreeNode("2026"); root.add(year); year.add(new DefaultMutableTreeNode("May")); year.add(new DefaultMutableTreeNode("June")); root.add(new DefaultMutableTreeNode("2025"));
        JTree tree = new JTree(root); tree.setVisibleRowCount(5); tree.addTreeSelectionListener(e -> put("branch", e.getPath().getLastPathComponent()));
        JScrollPane shelf = new JScrollPane(list), wood = new JScrollPane(tree), desk = new JScrollPane(table); desk.setPreferredSize(new Dimension(420, 130));
        shelf.getVerticalScrollBar().addAdjustmentListener(e -> put("rolled", e.getValue())); wood.setPreferredSize(new Dimension(150, 100));

        JTabbedPane tabs = new JTabbedPane();
        JPanel one = new JPanel(); one.setLayout(new BoxLayout(one, BoxLayout.Y_AXIS));
        one.add(row(button("Louder", () -> more("volume")), button("Delete order", () -> more("deleted")), button("Ask me", java_window::ask),
            button("Hang", () -> { put("hangs", 1); try { Thread.sleep(6000); } catch (InterruptedException e) { } put("hangs", 0); }), off));
        JButton turns = new JButton("Next"); turns.addActionListener(e -> { more("next"); turns.setText("Send order"); }); one.add(row(turns, loud, small, large, way));
        one.add(row(says, name, "City", city, "Code", code)); one.add(row("Note", new JScrollPane(note)));
        one.add(row(button("Save", () -> { put("name", name.getText()); put("city", city.getText()); put("code", new String(code.getPassword())); put("note", note.getText()); }), button("Remove", () -> put("removed", "first")), button("Remove", () -> put("removed", "second"))));
        one.add(row("Level", level, "Count", count)); one.add(row(desk, shelf, wood));
        JPanel two = new JPanel(); two.add(new JLabel("Nothing to see on this page yet")); two.add(button("Only here", () -> more("here")));
        tabs.add("Order", one); tabs.add("History", two); tabs.addChangeListener(e -> put("tab", tabs.getTitleAt(tabs.getSelectedIndex())));
        top.add(tabs); top.add(show, BorderLayout.SOUTH);
        top.setDefaultCloseOperation(WindowConstants.EXIT_ON_CLOSE); top.pack(); top.setLocation(60, 40); top.setVisible(true);
        put("open", true);
    }
}
