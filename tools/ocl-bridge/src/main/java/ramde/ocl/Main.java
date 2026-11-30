package ramde.ocl;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EDataType;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EPackage;
import org.eclipse.emf.ecore.EReference;
import org.eclipse.emf.ecore.EStructuralFeature;
import org.eclipse.emf.ecore.EcoreFactory;
import org.eclipse.emf.ecore.EcorePackage;
import org.eclipse.emf.ecore.impl.EPackageRegistryImpl;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.ocl.OCLInput;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.EcoreEnvironmentFactory;
import org.eclipse.ocl.ecore.OCL;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

public class Main {
    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().create();
    private static final Pattern DEF = Pattern.compile("(?m)^\\s*def\\b\\s*\\w*\\s*:\\s*(\\w+)\\s*:");

    public static void main(String[] args) throws Exception {
        Map<String, String> opts = new HashMap<>();
        for (int i = 0; i + 1 < args.length; i += 2) {
            opts.put(args[i], args[i + 1]);
        }
        JsonObject out = new JsonObject();
        try {
            run(opts, out);
        } catch (Exception e) {
            out.addProperty("error", e.getClass().getSimpleName() + ": " + e.getMessage());
            System.out.println(GSON.toJson(out));
            System.exit(2);
        }
        System.out.println(GSON.toJson(out));
    }

    private static JsonObject read(String path) throws Exception {
        return GSON.fromJson(Files.readString(Path.of(path), StandardCharsets.UTF_8), JsonObject.class);
    }

    private static void run(Map<String, String> opts, JsonObject out) throws Exception {
        JsonObject schema = read(opts.get("--schema"));
        JsonObject instance = read(opts.get("--instance"));
        String oclText = Files.readString(Path.of(opts.get("--ocl")), StandardCharsets.UTF_8);

        EPackage pkg = buildPackage(schema);
        Map<String, EObject> objects = buildObjects(pkg, instance);

        EPackageRegistryImpl registry = new EPackageRegistryImpl();
        registry.put(pkg.getNsURI(), pkg);
        OCL ocl = OCL.newInstance(new EcoreEnvironmentFactory(registry));
        List<Constraint> constraints = ocl.parse(new OCLInput(oclText));

        // The legacy API drops the name of a 'def'; recover it from the text, in document order.
        List<String> defNames = new ArrayList<>();
        Matcher m = DEF.matcher(oclText);
        while (m.find()) {
            defNames.add(m.group(1));
        }

        JsonArray violations = new JsonArray();
        JsonArray derived = new JsonArray();
        int defIndex = 0;
        for (Constraint k : constraints) {
            EClass ctx = (EClass) k.getConstrainedElements().get(0);
            boolean isDef = "definition".equals(k.getStereotype());
            String defName = isDef ? defNames.get(defIndex++) : null;
            for (Map.Entry<String, EObject> e : objects.entrySet()) {
                EObject obj = e.getValue();
                if (!ctx.isSuperTypeOf(obj.eClass())) {
                    continue;
                }
                JsonObject v = new JsonObject();
                v.addProperty("class", obj.eClass().getName());
                v.addProperty("object", e.getKey());
                if (isDef) {
                    Object value = ocl.evaluate(obj, k.getSpecification().getBodyExpression());
                    v.addProperty("name", defName);
                    boolean plain = value instanceof Number || value instanceof Boolean || value instanceof String;
                    v.add("value", GSON.toJsonTree(ocl.isInvalid(value) ? null : (plain ? value : String.valueOf(value))));
                    derived.add(v);
                } else if ("invariant".equals(k.getStereotype()) && !ocl.check(obj, k)) {
                    v.addProperty("constraint", k.getName());
                    violations.add(v);
                }
            }
        }
        out.add("violations", violations);
        out.add("derived", derived);
    }

    private static EPackage buildPackage(JsonObject schema) {
        EcoreFactory f = EcoreFactory.eINSTANCE;
        EPackage pkg = f.createEPackage();
        String name = schema.get("package").getAsString();
        pkg.setName(name);
        pkg.setNsPrefix(name);
        pkg.setNsURI("urn:ramde:" + name);

        JsonArray classes = schema.getAsJsonArray("classes");
        Map<String, EClass> byName = new LinkedHashMap<>();
        for (JsonElement c : classes) {
            JsonObject co = c.getAsJsonObject();
            EClass ec = f.createEClass();
            ec.setName(co.get("name").getAsString());
            ec.setAbstract(co.get("abstract").getAsBoolean());
            byName.put(ec.getName(), ec);
            pkg.getEClassifiers().add(ec);
        }
        for (JsonElement c : classes) {
            JsonObject co = c.getAsJsonObject();
            EClass ec = byName.get(co.get("name").getAsString());
            for (JsonElement s : co.getAsJsonArray("supers")) {
                ec.getESuperTypes().add(byName.get(s.getAsString()));
            }
            for (JsonElement a : co.getAsJsonArray("attrs")) {
                JsonObject ao = a.getAsJsonObject();
                EAttribute at = f.createEAttribute();
                at.setName(ao.get("name").getAsString());
                at.setEType(dataType(ao.get("type").getAsString()));
                multiplicity(at, ao.get("many").getAsBoolean());
                ec.getEStructuralFeatures().add(at);
            }
            for (JsonElement r : co.getAsJsonArray("refs")) {
                JsonObject ro = r.getAsJsonObject();
                EReference rf = f.createEReference();
                rf.setName(ro.get("name").getAsString());
                rf.setEType(byName.get(ro.get("target").getAsString()));
                rf.setContainment(ro.get("containment").getAsBoolean());
                multiplicity(rf, ro.get("many").getAsBoolean());
                ec.getEStructuralFeatures().add(rf);
            }
        }
        return pkg;
    }

    private static void multiplicity(EStructuralFeature feature, boolean many) {
        feature.setLowerBound(0);
        feature.setUpperBound(many ? -1 : 1);
    }

    private static EDataType dataType(String name) {
        switch (name) {
            case "EDouble": return EcorePackage.Literals.EDOUBLE;
            case "EInt": return EcorePackage.Literals.EINT;
            case "EBoolean": return EcorePackage.Literals.EBOOLEAN;
            default: return EcorePackage.Literals.ESTRING;
        }
    }

    private static Object convert(JsonElement v, EDataType type) {
        if (type == EcorePackage.Literals.EDOUBLE) return v.getAsDouble();
        if (type == EcorePackage.Literals.EINT) return v.getAsInt();
        if (type == EcorePackage.Literals.EBOOLEAN) return v.getAsBoolean();
        return v.getAsString();
    }

    private static Map<String, EObject> buildObjects(EPackage pkg, JsonObject instance) {
        Map<String, EObject> objects = new LinkedHashMap<>();
        JsonArray list = instance.getAsJsonArray("objects");
        for (JsonElement o : list) {
            JsonObject oo = o.getAsJsonObject();
            EClass ec = (EClass) pkg.getEClassifier(oo.get("class").getAsString());
            objects.put(oo.get("id").getAsString(), EcoreUtil.create(ec));
        }
        for (JsonElement o : list) {
            JsonObject oo = o.getAsJsonObject();
            EObject obj = objects.get(oo.get("id").getAsString());
            EClass ec = obj.eClass();
            for (Map.Entry<String, JsonElement> a : oo.getAsJsonObject("attrs").entrySet()) {
                EAttribute at = (EAttribute) ec.getEStructuralFeature(a.getKey());
                setValue(obj, at, a.getValue(), v -> convert(v, at.getEAttributeType()));
            }
            for (Map.Entry<String, JsonElement> r : oo.getAsJsonObject("refs").entrySet()) {
                EReference rf = (EReference) ec.getEStructuralFeature(r.getKey());
                setValue(obj, rf, r.getValue(), v -> objects.get(v.getAsString()));
            }
        }
        return objects;
    }

    @SuppressWarnings("unchecked")
    private static void setValue(EObject obj, EStructuralFeature feature, JsonElement value,
                                 Function<JsonElement, Object> mapper) {
        if (feature.isMany()) {
            List<Object> items = new ArrayList<>();
            for (JsonElement e : value.getAsJsonArray()) {
                items.add(mapper.apply(e));
            }
            ((List<Object>) obj.eGet(feature)).addAll(items);
        } else if (!value.isJsonNull()) {
            obj.eSet(feature, mapper.apply(value));
        }
    }
}
