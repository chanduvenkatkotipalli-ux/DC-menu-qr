from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    FileField,
    PasswordField,
    SelectChoice,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Remember me")
    submit = SubmitField("Sign in")


class ItemForm(FlaskForm):
    name = StringField("Item name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=300)])
    price = DecimalField(
        "Price (INR)",
        places=2,
        validators=[InputRequired(), NumberRange(min=0.01, max=999999.99)],
    )
    category_id = SelectField("Category", coerce=int, validators=[InputRequired()])
    dietary_type = SelectField(
        "Type",
        choices=[
            SelectChoice("", "Not specified"),
            SelectChoice("veg", "Veg"),
            SelectChoice("nonveg", "Non-veg"),
        ],
        validators=[Optional()],
    )
    is_available = BooleanField("Available", default=True)
    image = FileField("Food image")
    remove_image = BooleanField("Remove current image")
    submit = SubmitField("Save item")


class CategoryForm(FlaskForm):
    name = StringField("Category name", validators=[DataRequired(), Length(max=80)])
    description = StringField("Description / note", validators=[Optional(), Length(max=240)])
    submit = SubmitField("Save category")
