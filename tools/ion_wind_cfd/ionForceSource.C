// fvOption for simpleFoam: adds a fixed volume force to the momentum equation
// (field "ionForce", force/density, m/s^2), logs the force on the wall patch "wing"
// and writes the pressure and near-wall ion force along it. It does the logging itself because function objects are broken in the
// Ubuntu 24.04 build of OpenFOAM 1912.
#include "cellSetOption.H"
#include "fvMatrices.H"
#include "addToRunTimeSelectionTable.H"
#include "volFields.H"
#include "OFstream.H"
namespace Foam { namespace fv {
class ionForceSource : public cellSetOption
{
    autoPtr<volVectorField> f_;
    autoPtr<OFstream> log_;
public:
    TypeName("ionForceSource");
    ionForceSource(const word& name, const word& modelType, const dictionary& dict, const fvMesh& mesh)
    : cellSetOption(name, modelType, dict, mesh)
    {
        fieldNames_ = wordList(1, word("U")); applied_.setSize(1, false);
        IOobject io("ionForce", "0", mesh, IOobject::MUST_READ, IOobject::NO_WRITE);
        if (dict.get<bool>("force")) f_.reset(new volVectorField(io, mesh));
        log_.reset(new OFstream(fileName("wingForce.dat")));
        log_() << "# iter  pressure_x pressure_y  viscous_x viscous_y  (force/density, m^4/s^2)" << endl;
    }
    virtual void addSup(fvMatrix<vector>& eqn, const label) { if (f_.valid()) eqn += f_(); }
    virtual void correct(volVectorField& U)
    {
        const label it = mesh_.time().timeIndex();
        if (it % 10) return;
        const label w = mesh_.boundaryMesh().findPatchID("wing");
        const fvPatchScalarField& p = mesh_.lookupObject<volScalarField>("p").boundaryField()[w];
        const scalar nu = coeffs_.getOrDefault<scalar>("nu", 1.5e-5);
        const vector fp = gSum(p*mesh_.Sf().boundaryField()[w]);
        const vector fv = gSum(-nu*U.boundaryField()[w].snGrad()*mesh_.magSf().boundaryField()[w]);
        log_() << it << ' ' << fp.x() << ' ' << fp.y() << ' ' << fv.x() << ' ' << fv.y() << endl;
        if (it % 50) return;
        // Wall distribution for the boundary-layer analysis: face centre, pressure, and the
        // ion force in the cell next to the wall (both divided by density).
        OFstream wall(fileName("wingWall.dat"));
        const vectorField& c = mesh_.Cf().boundaryField()[w];
        const labelUList& cells = mesh_.boundary()[w].faceCells();
        forAll(c, i)
        {
            const vector f = f_.valid() ? f_()[cells[i]] : vector::zero;
            wall << c[i].x() << ' ' << c[i].y() << ' ' << p[i] << ' ' << f.x() << ' ' << f.y() << nl;
        }
    }
    virtual bool read(const dictionary& dict) { return cellSetOption::read(dict); }
};
defineTypeNameAndDebug(ionForceSource, 0);
addToRunTimeSelectionTable(option, ionForceSource, dictionary);
}}
